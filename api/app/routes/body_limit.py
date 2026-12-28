"""A size limit on JSON request bodies.

/export, /export/preview, /match, /recheck and the rest receive the whole
parsed CV back from the browser. Without a limit, one huge body could feed a
slow PDF render or eat the machine's memory. The largest real parse in our
local corpus is about 190 KB, so 1 MB leaves room for any real CV.

/parse is left out: it takes a file upload and checks its own 10 MB limit.
"""

from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_JSON_BYTES = 1024 * 1024
UNLIMITED_PATHS = {"/parse"}
TOO_LARGE = b'{"detail":"That request is too large."}'


class BodyTooLarge(Exception):
    pass


class BodyLimit:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in UNLIMITED_PATHS:
            await self.app(scope, receive, send)
            return

        declared = dict(scope["headers"]).get(b"content-length")
        if declared and declared.isdigit() and int(declared) > MAX_JSON_BYTES:
            await _refuse(send)
            return

        # a chunked body has no declared length: count it as it arrives
        seen = 0

        async def counting_receive() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > MAX_JSON_BYTES:
                    raise BodyTooLarge
            return message

        try:
            await self.app(scope, counting_receive, send)
        except BodyTooLarge:
            await _refuse(send)


async def _refuse(send: Send) -> None:
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [(b"content-type", b"application/json")],
        }
    )
    await send({"type": "http.response.body", "body": TOO_LARGE})
