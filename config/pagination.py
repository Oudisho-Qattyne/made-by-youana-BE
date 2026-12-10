from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """24 by default; admin tables can ask for up to 100 per page."""

    page_size = 24
    page_size_query_param = "page_size"
    max_page_size = 100
