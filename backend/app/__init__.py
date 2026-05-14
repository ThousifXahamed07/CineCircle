import asyncio
import types


# Motor 2.x is the compatible async driver line for PyMongo 3.12, but it still
# imports asyncio.coroutine, which Python 3.14 removed.
if not hasattr(asyncio, "coroutine"):
    asyncio.coroutine = types.coroutine
