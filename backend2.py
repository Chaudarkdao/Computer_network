from daemon.weaprous import WeApRous
app = WeApRous()
from daemon import Response
import os
WWW_DIR = os.path.join(os.path.dirname(__file__), "www")
@app.route("/index.html", methods=['GET'])
def index(headers, body):
    response = Response()
    content_length, content = response.build_content("login.html", WWW_DIR)
    response._header = "HTTP/1.1 200 OK\r\n"
    response._header += "Content-Type: text/html; charset=utf-8\r\n"
    response._header += "Content-Length: {}\r\n".format(len(content))
    response._header += "\r\n"
    response._content = content
    print("AAAAAAAAAAAA")
    return response

if __name__ == "__main__":
    app.prepare_address("0.0.0.0", 9002)
    app.run()