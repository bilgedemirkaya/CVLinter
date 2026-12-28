"""What can go wrong reading a CV, said in the visitor's words.

The parsers raise ReadError; main.py turns it into an HTTP answer, and
read.py uses it to decide when our own reader takes over from Affinda.
"""

# A failure on OUR side (config, account, network). Visitors can't act on a
# status code or a setting name, so the detail goes to the server log.
PARSER_UNAVAILABLE = "We can't read CVs right now. Try again in a few minutes."
UNREADABLE_FILE = (
    "We couldn't read this file. Export it again as a PDF or DOCX and try once more."
)
TOO_SLOW = "Reading your CV took too long. Try again in a minute."


class ReadError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def unavailable() -> ReadError:
    return ReadError(503, PARSER_UNAVAILABLE)


def unreadable() -> ReadError:
    return ReadError(422, UNREADABLE_FILE)
