# # -*- coding: utf-8 -*-

"""
daemon.request
~~~~~~~~~~~~~~~~~

This module provides a Request object to manage and persist 
request settings (cookies, auth, proxies).
"""
from .dictionary import CaseInsensitiveDict

class Request():
    """The fully mutable "class" `Request <Request>` object,
    containing the exact bytes that will be sent to the server.

    Instances are generated from a "class" `Request <Request>` object, and
    should not be instantiated manually; doing so may produce undesirable
    effects.

    Usage::

      >>> import deamon.request
      >>> req = request.Request()
      ## Incoming message obtain aka. incoming_msg
      >>> r = req.prepare(incoming_msg)
      >>> r
      <Request>
    """
    __attrs__ = [
        "method",
        "url",
        "headers",
        "body",
        "reason",
        "cookies",
        "body",
        "routes",
        "hook",
    ]

    def __init__(self):
        #: HTTP verb to send to the server.
        self.method = None
        #: HTTP URL to send the request to.
        self.url = None
        #: dictionary of HTTP headers.
        self.headers = None
        #: HTTP path
        self.path = None        
        # The cookies set used to create Cookie header
        self.cookies = None
        #: request body to send to the server.
        self.body = None
        #: Routes
        self.routes = {}
        #: Hook point for routed mapped-path
        self.hook = None

    def extract_request_line(self, request):
        try:
            lines = request.splitlines()
            first_line = lines[0]
            method, path, version = first_line.split()

            # if path == '/':
            #     path = '/index.html'
        except Exception:
            return None, None

        return method, path, version
             
    def prepare_headers(self, request):
        """Prepares the given HTTP headers."""
        lines = request.split('\r\n')
        headers = {}
        for line in lines[1:]:
            if ': ' in line:
                key, val = line.split(': ', 1)
                headers[key.lower()] = val
        return headers

    def prepare(self, request, routes=None):
        """Prepares the entire request with the given parameters."""

        # Prepare the request line from the request header
        self.method, self.path, self.version = self.extract_request_line(request)
        print("[Request] {} path {} version {}".format(self.method, self.path, self.version))

        #
        # @bksysnet Preapring the webapp hook with WeApRous instance
        # The default behaviour with HTTP server is empty routed
        #
        # TODO manage the webapp hook in this mounting point
        #
            # Chuẩn hoá routes và gán hook
        routes = routes or {}
        self.routes = routes

        if routes:
            # map theo (METHOD, PATH); nới lỏng "/" ~ "/index.html"
            method_up = (self.method or "").upper()
            alt_path = "/index.html" if self.path == "/" else self.path
            self.hook = (
                routes.get((method_up, self.path))
                or routes.get((method_up, alt_path))
            )
        else:
            # Không cấu hình routes thì đặt no-op để httpadapter vẫn chạy nhánh hook
            self.hook = (lambda **kwargs: None)

        ###
        # if not routes == {}:
        #     self.routes = routes
        #     self.hook = routes.get((self.method, self.path))
        #     #
        #     # self.hook manipulation goes here
        #     # ...
        #     #

        self.headers = self.prepare_headers(request)
        cookies = self.headers.get('cookie', '')
            #
            #  TODO: implement the cookie function here
            #        by parsing the header            #
                # Tách body
        head, sep, body = request.partition("\r\n\r\n")
        self.body = body

        # Parse Cookie header -> dict
        cookie_dict = {}
        cookie_str = cookies or ""
        for pair in cookie_str.split(";"):
            pair = pair.strip()
            if not pair or "=" not in pair:
                continue
            k, v = pair.split("=", 1)
            cookie_dict[k.strip()] = v.strip()
        self.cookies = cookie_dict

        # tiện: gán url = path
        self.url = self.path


        return

    def prepare_body(self, data, files, json=None):
    #     self.prepare_content_length(self.body)
    #     self.body = body
    #     #
    #     # TODO prepare the request authentication
    #     #
	# # self.auth = ...
    #     return
        if self.headers is None:
            self.headers = CaseInsensitiveDict()

        body_bytes = b""
        if json is not None:
            import json as _json
            body_bytes = _json.dumps(json).encode("utf-8")
            self.headers["Content-Type"] = "application/json; charset=utf-8"
        elif isinstance(data, (dict, list, tuple)):
            from urllib.parse import urlencode
            body_bytes = urlencode(data, doseq=True).encode("utf-8")
            self.headers["Content-Type"] = "application/x-www-form-urlencoded"
        elif isinstance(data, str):
            body_bytes = data.encode("utf-8")
            self.headers.setdefault("Content-Type", "text/plain; charset=utf-8")
        elif isinstance(data, (bytes, bytearray)):
            body_bytes = bytes(data)

        self.body = body_bytes
        self.prepare_content_length(self.body)
        return


    def prepare_content_length(self, body):
    #     self.headers["Content-Length"] = "0"
    #     #
    #     # TODO prepare the request authentication
    #     #
	# # self.auth = ...
    #     return
        if self.headers is None:
            self.headers = CaseInsensitiveDict()
        if isinstance(body, (bytes, bytearray)):
            length = len(body)
        elif isinstance(body, str):
            length = len(body.encode("utf-8"))
        else:
            length = 0
        self.headers["Content-Length"] = str(length)
        return


    def prepare_auth(self, auth, url=""):
    #     #
    #     # TODO prepare the request authentication
    #     #
	# # self.auth = ...
    #     return
        self.auth = None
        if not auth:
            return
        try:
            user, pwd = auth
        except Exception:
            return

        import base64
        token = "{}:{}".format(user, pwd).encode("utf-8")

        b64 = base64.b64encode(token).decode("ascii")
        if self.headers is None:
            self.headers = CaseInsensitiveDict()
        self.headers["Authorization"] = "Basic {}".format(b64)
        self.auth = ("basic", user)
        return

    def prepare_cookies(self, cookies):
            self.headers["Cookie"] = cookies
