class OrderError(Exception):
    """A placement or transition rule was violated; the API turns this into 400."""

    def __init__(self, detail: str, code: str = "invalid_order"):
        super().__init__(detail)
        self.detail = detail
        self.code = code
