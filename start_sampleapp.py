# -*- coding: utf-8 -*-
#
# Copyright (C) 2025 pdnguyen of HCMC University of Technology VNU-HCM.
# All rights reserved.
# This file is part of the CO3093/CO3094 course,
# and is released under the "MIT License Agreement". Please see the LICENSE
# file that should have been included as part of this package.
#
# WeApRous release
#
# The authors hereby grant to Licensee personal permission to use
# and modify the Licensed Source Code for the sole purpose of studying
# while attending the course
#
"""

~~~~~~~~~~~~~~~~~

This module provides a sample RESTful web application using the WeApRous framework.

It defines basic route handlers and launches a TCP-based backend server to serve
HTTP requests. The application includes a login endpoint and a greeting endpoint,
and can be configured via command-line arguments.
"""

import json
import socket
import argparse
import urlparse
from daemon.weaprous import WeApRous
from daemon import Response
PORT = 8000  
import os

WWW_DIR = os.path.join(os.path.dirname(__file__), "www")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
app = WeApRous()
@app.route("/login", methods=['GET'])
def login(headers, body):

    response = Response()
    content_length, content = response.build_content("/login.html", "www/")
    response.headers['Content-Type'] = 'text/html; charset=utf-8'
    response._content = content
    response._header = "HTTP/1.1 200 OK\r\n"
    response._header += "Content-Type: text/html; charset=utf-8\r\n"
    response._header += "Content-Length: {}\r\n".format(len(content))
    response._header += "\r\n"  
    return response

@app.route('/login_post', methods=['POST'])
def login(headers="guest", body="anonymous"):
    """
    Handle user login via POST request.

    This route simulates a login process and prints the provided headers and body
    to the console.

    :param headers (str): The request headers or user identifier.
    :param body (str): The request body or login payload.
    """
    try:
        params = urlparse.parse_qs(body)
        username = params.get("username", [""])[0]
        password = params.get("password", [""])[0]
        response = Response()
        print(username)
        print(password)
        if username == "admin" and password == "123":
            session_id = str(hash(username + password))
            
            response.status_code = 200
            
         
            response._header = "HTTP/1.1 200 OK\r\n"
            response._header += "Content-Type: application/json\r\n"
            response._header += "Set-Cookie: auth=true\r\n" 
            response._header += "\r\n"  
            response.headers['Content-Type'] = 'application/json'
            response._content = json.dumps({
                "status": "success", 
                "message": "Login successful",
                "user": username,
                "session_id": session_id,
                "redirect_url": "/dashboard"
            }).encode('utf-8')
            response._header += "Content-Length: {}\r\n".format(len(response._content))
        else:
            print("[DEBUG] Login FAILED - username: '{}', password: '{}'".format(username, password))
            response._header = "HTTP/1.1 401 Unauthorized\r\n"
            response._header += "Set-Cookie: auth=false\r\n" 
            response._header += "Content-Type: application/json\r\n" 
            response._header += "\r\n"  
            response._content = json.dumps({
                "status": "error",
                "message": "Invalid username or password",
                "hint": "Use admin/123"
            }).encode('utf-8')
            response._header += "Content-Length: {}\r\n".format(len(response._content))
    except Exception as e:

        response._header = "HTTP/1.1 500 Internal Server Error\r\n"
        response._header += "Content-Type: application/json\r\n"
        
        response._header += "\r\n"  
        response._content = json.dumps({
    "status": "error",
    "message": "Login failed: {}".format(str(e))
}).encode('utf-8')
        response._header += "Content-Length: {}\r\n".format(len(response._content))
    return response
@app.route("/", methods=['GET'])
def index(headers, body):

    response = Response()
    
    
    auth_cookie_present = False
    if 'cookie' in headers:
        cookies = headers['cookie'].split(';')
        for cookie in cookies:
            if cookie.strip() == 'auth=true':
                auth_cookie_present = True
                break
    
    
    if not auth_cookie_present:
        response._content = b"401 Unauthorized page"
       
        response._header = "HTTP/1.1 401 Unauthorized\r\n"
        response._header += "Content-Type: text/html; charset=utf-8\r\n"
        response._header += "Content-Length: {}\r\n".format(len(content))
        response._header += "\r\n"
        
        return response
    
    
    
    content_length, content = response.build_content("index.html", WWW_DIR)
    response._header = "HTTP/1.1 200 OK\r\n"
    response._header += "Content-Type: text/html; charset=utf-8\r\n"
    response._header += "Content-Length: {}\r\n".format(len(content))
    response._header += "\r\n"
    response._content = content
    print("AAAAAAAAAAAA")
    return response

@app.route("/css/styles.css", methods=['GET'])
def css(headers, body):
    response = Response()
    content_length, content = response.build_content("css/styles.css", STATIC_DIR)
    response._header = "HTTP/1.1 200 OK\r\n"
    response._header += "Content-Type: text/css\r\n"
    response._header += "Content-Length: {}\r\n".format(len(content))
    response._header += "\r\n"
    response._content = content
    return response
@app.route("/images/welcome.png", methods=['GET'])
def img(headers, body):
    response = Response()
    content_length, content = response.build_content("/images/welcome.png", STATIC_DIR)
    response._header = "HTTP/1.1 200 OK\r\n"
    response._header += "Content-Type: image/png\r\n"
    response._header += "Content-Length: {}\r\n".format(len(content))
    response._header += "\r\n"  # Kết thúc header
    response._content = content
    return response


if __name__ == "__main__":

    parser = argparse.ArgumentParser(prog='Backend', description='', epilog='Beckend daemon')
    parser.add_argument('--server-ip', default='0.0.0.0')
    parser.add_argument('--server-port', type=int, default=PORT)
 
    args = parser.parse_args()
    ip = args.server_ip
    port = args.server_port


    app.prepare_address(ip, port)
    app.run()