"""The wrapper that takes the place of a decorated test.

Docs: architecture/counting.md#the-test-wrapper
"""

import inspect
import sys
from collections.abc import Awaitable, Callable, Collection, Coroutine
from dataclasses import dataclass
from functools import wraps
from typing import Any

if sys.version_info >= (3, 14):
    from annotationlib import Format


@dataclass(frozen=True, kw_only=True, eq=False)
class TestWrapperMaker:
    """What one decorator does with a test, and the making of the test that does it.

    Docs: architecture/counting.md#the-test-wrapper
    """

    run: Callable[[Callable[..., Any]], Any]
    """Runs one call of a sync test and returns its result.

    It gets the test with the arguments of `pytest` already filled in, and calls it with those of `supplied_names` by
    keyword.
    """

    run_async: Callable[[Callable[..., Awaitable[Any]]], Awaitable[Any]]
    """Does the same for an `async def` test, whose result it awaits."""

    decorator_name: str
    """The name of the decorator, for the errors."""

    supplied_names: Collection[str] = ()
    """The names of the arguments that the decorator passes itself.

    The signature of the returned test leaves them out, so `pytest` does not look for fixtures with these names.
    """

    def wrap(self, test: Callable[..., Any]) -> Callable[..., Any]:
        """Return a test that runs the given one in the decorator's way and looks like it to `pytest`.

        Args:
            test: The decorated test. For a static or class method, the function inside is wrapped, and the result is
                the same kind of method.

        Raises:
            TypeError: The target is a class, a generator function or an async generator function.
        """
        if isinstance(test, (staticmethod, classmethod)):
            return type(test)(self.wrap(test.__func__))
        if inspect.isclass(test):
            raise TypeError(
                f"{self.decorator_name} decorates a test function, but got the class {test!r}. "
                "Decorate its test methods instead."
            )
        if inspect.isgeneratorfunction(test) or inspect.isasyncgenfunction(test):
            raise TypeError(
                f"{self.decorator_name} decorates a test function, but got the generator function {test!r}. "
                "Its body would not run while the work is counted."
            )

        wrapper: Callable[..., Any]
        if inspect.iscoroutinefunction(test):

            @wraps(test)
            async def run_wrapped_async(*args: Any, **kwargs: Any) -> Any:
                return await self.run_async(self.fill_in_arguments(test, *args, **kwargs))

            wrapper = run_wrapped_async
        else:

            @wraps(test)
            def run_wrapped(*args: Any, **kwargs: Any) -> Any:
                return self.run(self.fill_in_arguments(self.refuse_awaitable_result(test), *args, **kwargs))

            wrapper = run_wrapped

        if self.supplied_names:
            # `inspect.signature`, and so `pytest`, reads this attribute before it looks at the wrapped test.
            # It is set through `__dict__`, because type checkers know no such attribute of a function.
            wrapper.__dict__["__signature__"] = self.make_signature_without(self.supplied_names, test)
        return wrapper

    def refuse_awaitable_result(self, test: Callable[..., Any]) -> Callable[..., Any]:
        """Return a function that calls a sync test and raises `TypeError` when its result has to be awaited.

        Args:
            test: The test function, which is no `async def` function.
        """

        def call_test(*args: Any, **kwargs: Any) -> Any:
            result = test(*args, **kwargs)
            if inspect.isawaitable(result):
                if isinstance(result, Coroutine):
                    # Python would also warn that it was never awaited.
                    result.close()
                raise TypeError(
                    f"{self.decorator_name} judges a test when it returns, but {test!r} returned {result!r}, "
                    f"whose work runs only when it is awaited. "
                    f"Another decorator hides the `async def`: move {self.decorator_name} under it, "
                    f"directly above the `async def`."
                )
            return result

        return call_test

    @staticmethod
    def fill_in_arguments(test: Callable[..., Any], /, *args: Any, **kwargs: Any) -> Callable[..., Any]:
        """Return a function that calls the test with these arguments and the keyword arguments it gets itself.

        Unlike with `functools.partial`, an argument given in both places is Python's own `TypeError`. So a decorator
        that is applied twice does not silently replace what the other one supplies.

        Args:
            test: The test function. It is positional only, because the test may have an argument of this name.
            args: The positional arguments that `pytest` passed.
            kwargs: The keyword arguments that `pytest` passed.
        """

        def call_test(**supplied_arguments: Any) -> Any:
            return test(*args, **kwargs, **supplied_arguments)

        return call_test

    @staticmethod
    def make_signature_without(names: Collection[str], test: Callable[..., Any]) -> inspect.Signature:
        """Return the signature of the test without some of its parameters.

        Args:
            names: The names of the parameters to leave out. The test may lack them.
            test: The test function.
        """
        if sys.version_info >= (3, 14):
            # An annotation may name something that is only imported for type checkers. Python 3.14 evaluates it here.
            signature = inspect.signature(test, annotation_format=Format.FORWARDREF)
        else:
            signature = inspect.signature(test)
        return signature.replace(
            parameters=[parameter for name, parameter in signature.parameters.items() if name not in names]
        )
