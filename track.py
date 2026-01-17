# # -*- coding: utf-8 -*-

import json
import threading
import sys
import os
import time
from datetime import datetime
from daemon.weaprous import WeApRous
from daemon import Response

import urlparse

active_peers = []
channels = {}
users = {}
messages = {}  
peer_lock = threading.Lock()
channel_lock = threading.Lock()
user_lock = threading.Lock()
message_lock = threading.Lock()  

app = WeApRous()

DB_DIR = 'db'
WWW_DIR = os.path.join(os.path.dirname(__file__), "www")
CHANNELS_FILE = os.path.join(DB_DIR, 'channels.json')
USERS_FILE = os.path.join(DB_DIR, 'users.json')
MESSAGES_FILE = os.path.join(DB_DIR, 'messages.json')  

if not os.path.exists(DB_DIR):
    os.makedirs(DB_DIR)
if not os.path.exists(WWW_DIR):
    os.makedirs(WWW_DIR)

def load_users():
    global users
    try:
        if os.path.exists(USERS_FILE):
            with open(USERS_FILE, 'r') as f:
                users = json.load(f)
        else:
            users = {}
            save_users()
    except Exception as e:
        print "Error loading users: %s" % str(e)
        users = {}

def save_users():
    try:
        with open(USERS_FILE, 'w') as f:
            json.dump(users, f, indent=2)
    except Exception as e:
        print "Error saving users: %s" % str(e)

def load_channels():
    global channels
    try:
        if os.path.exists(CHANNELS_FILE):
            with open(CHANNELS_FILE, 'r') as f:
                channels = json.load(f)
        else:
            channels = {
                "general": {
                    "name": "General Chat",
                    "members": [],
                    "access": "public",
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                },
                "random": {
                    "name": "Random Talk", 
                    "members": [],
                    "access": "public",
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
            }
            save_channels()
    except Exception as e:
        print "Error loading channels: %s" % str(e)
        channels = {}

def save_channels():
    try:
        with open(CHANNELS_FILE, 'w') as f:
            json.dump(channels, f, indent=2)
    except Exception as e:
        print "Error saving channels: %s" % str(e)


def load_messages():
    global messages
    try:
        if os.path.exists(MESSAGES_FILE):
            with open(MESSAGES_FILE, 'r') as f:
                messages = json.load(f)
        else:
            messages = {}
            save_messages()
    except Exception as e:
        print "Error loading messages: %s" % str(e)
        messages = {}

# NEW: Save messages to file
def save_messages():
    try:
        with open(MESSAGES_FILE, 'w') as f:
            json.dump(messages, f, indent=2)
    except Exception as e:
        print "Error saving messages: %s" % str(e)

def get_username_from_cookie(headers):
    """Extract username from cookie in headers"""
    if not headers:
        return None
    
    cookies_str = ""
    

    if isinstance(headers, dict):
        cookies_str = headers.get('Cookie', '') or headers.get('cookie', '')
    

    elif isinstance(headers, str):
        for line in headers.split('\r\n'):
            if line.lower().startswith('cookie:'):
                cookies_str = line.split(':', 1)[1].strip()
                break
    

    if cookies_str:
        for cookie in cookies_str.split(';'):
            cookie = cookie.strip()
            if '=' in cookie:
                key, value = cookie.split('=', 1)
                if key.strip() == 'username':
                    return value.strip()
    
    return None

def build_response(content, content_type="text/html", status_code="200 OK", cookies=None):
    response = Response()

    if isinstance(content, unicode):
        content = content.encode('utf-8')
        
    response._header = "HTTP/1.1 {}\r\n".format(status_code)
    response._header += "Content-Type: {}; charset=utf-8\r\n".format(content_type)
    
    if cookies:
        for cookie in cookies:
            response._header += "Set-Cookie: {}\r\n".format(cookie)
    
    response._header += "Content-Length: {}\r\n".format(len(content))
    response._header += "\r\n"
    response._content = content
    return response

def serve_html(filename, username=None):
    """Serve HTML file with optional username auto-fill"""
    try:
        filepath = os.path.join(WWW_DIR, filename)
        with open(filepath, 'r') as f:
            content = f.read().decode('utf-8')
        

        if username:
            if isinstance(username, str):
                username = username.decode('utf-8')
            content = content.replace('id="username" value=""', 'id="username" value="{}" readonly'.format(username))
            content = content.replace('name="username" value=""', 'name="username" value="{}" readonly'.format(username))
        
        return build_response(content)
    except Exception as e:
        error_content = "<html><body><h1>Error</h1><p>{}</p></body></html>".format(str(e))
        return build_response(error_content, status_code="500 Internal Server Error")

def require_login(headers):
    """Check if user is logged in"""
    username = get_username_from_cookie(headers)
    if not username:
        return None, build_response("""
        <html><body>
        <h1>Access Denied</h1>
        <p>Please <a href="/login">login</a> first.</p>
        </body></html>
        """, status_code="401 Unauthorized")
    
    with user_lock:
        if username not in users:
            return None, build_response("""
            <html><body>
            <h1>Access Denied</h1>
            <p>Invalid user. Please <a href="/login">login</a> again.</p>
            </body></html>
            """, status_code="401 Unauthorized")
    
    return username, None


load_users()
load_channels()
load_messages() 
@app.route('/channel-chat', methods=['GET'])
def serve_channel_chat(headers, body):
    """Serve the channel chat interface"""
    username, error_response = require_login(headers)
    if error_response:
        return error_response
    
    return serve_html('channel-chat.html', username)

@app.route('/api/channels/messages', methods=['POST'])
def get_channel_messages(headers, body):
    """Get messages for a specific channel"""
    username, error_response = require_login(headers)
    if error_response:
        return {"status": "error", "message": "auth_required"}, 401
    
    try:
        data = json.loads(body) if body else {}
        channel_id = data.get('channel_id', '')
        
        if not channel_id:
            return {"status": "error", "message": "channel_id required"}, 400
        

        with channel_lock:
            if channel_id not in channels:
                return {"status": "error", "message": "Channel not found"}, 404
            
            if username not in channels[channel_id]['members']:
                return {"status": "error", "message": "Not a member of this channel"}, 403
        

        with message_lock:
            channel_messages = messages.get(channel_id, [])
        
        return {
            "status": "success", 
            "messages": channel_messages,
            "channel_name": channels[channel_id]['name']
        }, 200
        
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500

@app.route('/api/channels/send-message', methods=['POST'])
def send_channel_message(headers, body):
    """Send a message to a channel"""
    username, error_response = require_login(headers)
    if error_response:
        return {"status": "error", "message": "auth_required"}, 401
    
    try:
        data = json.loads(body) if body else {}
        channel_id = data.get('channel_id', '')
        message_text = data.get('message', '').strip()
        
        if not channel_id:
            return {"status": "error", "message": "channel_id required"}, 400
        
        if not message_text:
            return {"status": "error", "message": "Message cannot be empty"}, 400
        

        with channel_lock:
            if channel_id not in channels:
                return {"status": "error", "message": "Channel not found"}, 404
            
            if username not in channels[channel_id]['members']:
                return {"status": "error", "message": "Not a member of this channel"}, 403
        
        
        message_data = {
            "id": int(time.time() * 1000),  
            "username": username,
            "message": message_text,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "channel_id": channel_id
        }
        

        with message_lock:
            if channel_id not in messages:
                messages[channel_id] = []
            messages[channel_id].append(message_data)
            

            if len(messages[channel_id]) > 100:
                messages[channel_id] = messages[channel_id][-100:]
            
            save_messages()
        
        print "Message sent to channel %s by %s: %s" % (channel_id, username, message_text[:50])
        
        return {
            "status": "success", 
            "message_id": message_data["id"],
            "timestamp": message_data["timestamp"]
        }, 201
        
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500

@app.route('/api/channels/check-new-messages', methods=['POST'])
def check_new_messages(headers, body):
    """Check for new messages since last message ID"""
    username, error_response = require_login(headers)
    if error_response:
        return {"status": "error", "message": "auth_required"}, 401
    
    try:
        data = json.loads(body) if body else {}
        channel_id = data.get('channel_id', '')
        last_message_id = data.get('last_message_id', 0)
        
        if not channel_id:
            return {"status": "error", "message": "channel_id required"}, 400
        
 
        with channel_lock:
            if channel_id not in channels:
                return {"status": "error", "message": "Channel not found"}, 404
            
            if username not in channels[channel_id]['members']:
                return {"status": "error", "message": "Not a member of this channel"}, 403
        

        with message_lock:
            channel_messages = messages.get(channel_id, [])
            new_messages = [msg for msg in channel_messages if msg["id"] > last_message_id]
        
        has_new = len(new_messages) > 0
        
        return {
            "status": "success", 
            "has_new": has_new,
            "new_messages": new_messages if has_new else [],
            "last_message_id": channel_messages[-1]["id"] if channel_messages else last_message_id
        }, 200
        
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500

@app.route('/', methods=['GET'])
def serve_index(headers, body):
    """Serve the main index page"""
    return serve_html('index1.html')

@app.route('/register', methods=['GET'])
def serve_register(headers, body):
    return serve_html('register.html')

@app.route('/register', methods=['POST'])
def register_user(headers, body):
    try:
        
        params = urlparse.parse_qs(body)
        username = params.get("username", [""])[0].strip()
        password = params.get("password", [""])[0]
        
        if not username or not password:
            return build_response("""
            <html><body>
            <h1>Registration Failed</h1>
            <p>Username and password are required</p>
            <a href="/register">Try Again</a>
            </body></html>
            """, status_code="400 Bad Request")
        
        with user_lock:
            if username in users:
                return build_response("""
                <html><body>
                <h1>Registration Failed</h1>
                <p>Username already exists</p>
                <a href="/register">Try Again</a>
                </body></html>
                """, status_code="409 Conflict")
            
            users[username] = {
                "password": password,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            save_users()
        
        print "User registered: %s" % username
        
        
        content = """
        <html>
        <head>
            <meta http-equiv="refresh" content="2; url=/login">
        </head>
        <body>
            <h1>Registration Successful! (OK)</h1>
            <p>User <strong>{}</strong> has been registered.</p>
            <p>Redirecting to login page...</p>
            <a href="/login">Click here to login</a>
        </body>
        </html>
        """.format(username)
        return build_response(content)
        
    except Exception as e:
        return build_response("""
        <html><body>
        <h1>Registration Failed</h1>
        <p>{}</p>
        <a href="/register">Try Again</a>
        </body></html>
        """.format(str(e)), status_code="500 Internal Server Error")

@app.route('/login', methods=['GET'])
def serve_login(headers, body):
    return serve_html('login1.html')

@app.route('/login', methods=['POST'])
def peer_login(headers, body):
    try:
        
        params = urlparse.parse_qs(body)
        username = params.get("username", [""])[0].strip()
        password = params.get("password", [""])[0]
        
        if not username or not password:
            return build_response("""
            <html><body>
            <h1>Login Failed</h1>
            <p>Username and password are required</p>
            <a href="/login">Try Again</a>
            </body></html>
            """, status_code="400 Bad Request")
        
        with user_lock:
            if username not in users or users[username]['password'] != password:
                return build_response("""
                <html><body>
                <h1>Login Failed</h1>
                <p>Invalid username or password</p>
                <a href="/login">Try Again</a>
                </body></html>
                """, status_code="401 Unauthorized")
        
       
        expires = time.time() + 3600
        cookie = "username={}; Path=/; Max-Age=3600".format(username)
        
        content = """
        <html>
        <body>
            <h1>Login Successful!</h1>
            <p>Welcome back, {}!</p>
            <a href="/submit-info">Submit Peer Information</a>
        </body>
        </html>
        """.format(username)
        return build_response(content, cookies=[cookie])
        
    except Exception as e:
        return build_response("""
        <html><body>
        <h1>Login Failed</h1>
        <p>{}</p>
        <a href="/login">Try Again</a>
        </body></html>
        """.format(str(e)), status_code="500 Internal Server Error")

@app.route('/logout', methods=['GET'])
def logout(headers, body):
    content = """
    <html>
    <body>
        <h1>Logged Out</h1>
        <p>You have been logged out successfully.</p>
        <a href="/">Back to Home</a>
    </body>
    </html>
    """
    
    return build_response(content, cookies=["username=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT"])

@app.route('/submit-info', methods=['GET'])
def serve_submit_info(headers, body):
    username, error_response = require_login(headers)
    if error_response:
        return error_response
    
    return serve_html('submit_info.html', username)

@app.route('/submit-info', methods=['POST'])
def update_peer_info(headers, body):
    username, error_response = require_login(headers)
    if error_response:
        return error_response
    
    try:
        
        params = urlparse.parse_qs(body)
        ip = params.get("ip", [""])[0]
        port = params.get("port", [""])[0]
        
        if not ip or not port:
            return build_response("""
            <html><body>
            <h1>Submission Failed</h1>
            <p>IP and port are required</p>
            <a href="/submit-info">Try Again</a>
            </body></html>
            """, status_code="400 Bad Request")
        
        with peer_lock:
            
            active_peers[:] = [p for p in active_peers if p.get('username') != username]
            
            
            new_peer = {
                "username": username,
                "ip": ip,
                "port": port,
                "last_seen": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "status": "online"
            }
            active_peers.append(new_peer)
        
        print "Peer info updated: %s (%s:%s)" % (username, ip, port)
        
        content = """
        <html>
        <body>
            <h1>Peer Information Submitted! (OK)</h1>
            <p><strong>Username:</strong> {}</p>
            <p><strong>IP:</strong> {}</p>
            <p><strong>Port:</strong> {}</p>
            <div style="margin-top: 20px;">
                <a href="/getlist" style="padding: 10px; background: #17a2b8; color: white; text-decoration: none;">View Peer List</a>
                <a href="/" style="padding: 10px; background: #6c757d; color: white; text-decoration: none; margin-left: 10px;">Home</a>
            </div>
        </body>
        </html>
        """.format(username, ip, port)
        
        return build_response(content)
        
    except Exception as e:
        return build_response("""
        <html><body>
        <h1>Submission Failed</h1>
        <p>{}</p>
        <a href="/submit-info">Try Again</a>
        </body></html>
        """.format(str(e)), status_code="500 Internal Server Error")

@app.route('/getlist', methods=['GET'])
def serve_getlist(headers, body):
    username, error_response = require_login(headers)
    if error_response:
        return error_response
    
    return serve_html('getlist.html', username)

@app.route('/getlist', methods=['POST'])
def get_active_peers(headers, body):
    username, error_response = require_login(headers)
    if error_response:
        return error_response
    
    try:
        # SỬA LỖI: Dùng urlparse.parse_qs cho Python 2
        params = urlparse.parse_qs(body)
        search_username = params.get("search_username", [""])[0].strip().lower()
        
        with peer_lock:
            filtered_peers = active_peers
            if search_username:
                filtered_peers = [p for p in active_peers 
                                  if search_username in p.get('username', '').lower()]
            
            html_content = """
            <html>
            <head>
                <title>Peer List</title>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 20px; }}
                    table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
                    th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                    th {{ background-color: #f2f2f2; }}
                    .back-link {{ margin-top: 20px; }}
                    .user-info {{ background: #e9ecef; padding: 10px; border-radius: 5px; margin-bottom: 20px; }}
                </style>
            </head>
            <body>
                <div class="user-info">
                    <strong>Logged in as:</strong> {} | 
                    <a href="/logout">Logout</a>
                </div>
                <h1>Active Peers</h1>
                <p>Total: {}, Showing: {}</p>
            """.format(username, len(active_peers), len(filtered_peers))
            
            if filtered_peers:
                html_content += """
                <table>
                    <tr>
                        <th>Username</th>
                        <th>IP</th>
                        <th>Port</th>
                        <th>Status</th>
                        <th>Last Seen</th>
                    </tr>
                """
                for peer in filtered_peers:
                    html_content += """
                    <tr>
                        <td>{}</td>
                        <td>{}</td>
                        <td>{}</td>
                        <td>{}</td>
                        <td>{}</td>
                    </tr>
                    """.format(peer['username'], peer['ip'], peer['port'], peer['status'], peer['last_seen'])
                html_content += "</table>"
            else:
                html_content += "<p>No peers found</p>"
            
            html_content += """
                <div class="back-link">
                    <a href="/getlist">Back to Search</a> | 
                    <a href="/">Home</a>
                </div>
            </body>
            </html>
            """
            
            return build_response(html_content)
            
    except Exception as e:
        return build_response("""
        <html><body>
        <h1>Error</h1>
        <p>Failed to get peer list: {}</p>
        <a href="/getlist">Back</a>
        </body></html>
        """.format(str(e)), status_code="500 Internal Server Error")

#
# ===== PHẦN MỚI THÊM CHO P2P CLIENT =====
#
@app.route('/api/get-peers', methods=['GET'])
def get_peers_json(headers, body):
    """
    API endpoint mới (dạng JSON) để client P2P lấy danh sách peer.
    Yêu cầu phải đăng nhập (gửi cookie).
    """
    username, error_response = require_login(headers)
    if error_response:
        # Nếu chưa đăng nhập, trả về lỗi JSON
        return {"status": "error", "message": "auth_required"}, 401
    
    with peer_lock:
        # 2. Lấy danh sách peer, nhưng loại bỏ chính peer đang yêu cầu
        # (Vì client không cần kết nối P2P với chính nó)
        peer_list = [p for p in active_peers if p.get('username') != username]
    
    # 3. Trả về danh sách peer dưới dạng JSON
    return {"status": "success", "peers": peer_list}, 200
#
# ===== KẾT THÚC PHẦN MỚI THÊM =====
#

# Channel routes với authentication
@app.route('/channels/list', methods=['GET'])
def list_all_channels(headers, body):
    username, error_response = require_login(headers)
    if error_response:
        return {"status": "error", "message": "auth_required"}, 401
    
    try:
        with channel_lock:
            channel_list = []
            # Dùng iteritems() cho Python 2
            for channel_id, info in channels.iteritems():
                channel_list.append({
                    "id": channel_id,
                    "name": info['name'],
                    "members_count": len(info['members']),
                    "access": info['access'],
                    "description": info.get('description', ''),
                    "created_at": info.get('created_at', '')
                })
        return {"channels": channel_list}, 200
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500

@app.route('/channels/create', methods=['POST'])
def create_channel(headers, body):
    username, error_response = require_login(headers)
    if error_response:
        return {"status": "error", "message": "auth_required"}, 401
    
    try:
        data = json.loads(body)
        name = data.get('name', '').strip()
        access = data.get('access', 'public')
        description = data.get('description', '')
        
        if not name:
            return {"status": "error", "message": "Channel name required"}, 400
        
        channel_id = name.lower().replace(' ', '-')
        
        with channel_lock:
            if channel_id in channels:
                return {"status": "error", "message": "Channel already exists"}, 409
            
            channels[channel_id] = {
                "name": name,
                "members": [username],  # Auto-join creator
                "access": access,
                "created_at": datetime.now().isoformat(),
                "description": description,
                "creator": username
            }
            save_channels()
        
        return {
            "status": "success",
            "channel_id": channel_id,
            "message": "Channel '{}' created".format(name)
        }, 201
        
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500

@app.route('/join-channel', methods=['POST'])
def join_channel(headers, body):
    username, error_response = require_login(headers)
    if error_response:
        return {"status": "error", "message": "auth_required"}, 401
    
    try:
        data = json.loads(body) if body else {}
        channel_id = data.get('channel_id', '')
        
        if not channel_id:
            return {"status": "error", "message": "channel_id required"}, 400
        
        with channel_lock:
            if channel_id not in channels:
                return {"status": "error", "message": "Channel not found"}, 404
            
            if username not in channels[channel_id]['members']:
                channels[channel_id]['members'].append(username)
                save_channels()
        
        return {"status": "success", "message": "Joined channel {}".format(channel_id)}, 200
        
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500

@app.route('/leave-channel', methods=['POST'])
def leave_channel(headers, body):
    username, error_response = require_login(headers)
    if error_response:
        return {"status": "error", "message": "auth_required"}, 401
    
    try:
        data = json.loads(body) if body else {}
        channel_id = data.get('channel_id', '')
        
        if not channel_id:
            return {"status": "error", "message": "channel_id required"}, 400
        
        with channel_lock:
            if channel_id not in channels:
                return {"status": "error", "message": "Channel not found"}, 404
            
            if username in channels[channel_id]['members']:
                channels[channel_id]['members'].remove(username)
                save_channels()
        
        return {"status": "success", "message": "Left channel {}".format(channel_id)}, 200
        
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500

@app.route('/channels/peer-channels', methods=['POST'])
def get_peer_channels(headers, body):
    username, error_response = require_login(headers)
    if error_response:
        return {"status": "error", "message": "auth_required"}, 401
    
    try:
        data = json.loads(body) if body else {}
        target_username = data.get('username', '').strip()
        
        if not target_username:
            return {"status": "error", "message": "username required"}, 400
        
        # Check if peer is online
        with peer_lock:
            is_online = any(p.get('username') == target_username and p.get('status') == 'online' for p in active_peers)
        
        with channel_lock:
            peer_channels = []
            # Dùng iteritems() cho Python 2
            for channel_id, info in channels.iteritems():
                if target_username in info['members']:
                    peer_channels.append({
                        "id": channel_id,
                        "name": info['name'],
                        "access": info['access'],
                        "members_count": len(info['members']),
                        "description": info.get('description', ''),
                        "created_at": info.get('created_at', '')
                    })
        
        return {
            "status": "success",
            "username": target_username,
            "is_online": is_online,
            "channels": peer_channels,
            "count": len(peer_channels)
        }, 200
        
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500

@app.route('/channels/user-channels', methods=['POST'])
def get_user_channels(headers, body):
    username, error_response = require_login(headers)
    if error_response:
        return {"status": "error", "message": "auth_required"}, 401
    
    try:
        with channel_lock:
            user_channels = []
            # Dùng iteritems() cho Python 2
            for channel_id, info in channels.iteritems():
                if username in info['members']:
                    user_channels.append({
                        "id": channel_id,
                        "name": info['name'],
                        "access": info['access'],
                        "members_count": len(info['members'])
                    })
        
        return {"channels": user_channels}, 200
        
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500

# Server startup
def start_server(ip, port):
    try:
        print "Tracker Server starting at http://{0}:{1}".format(ip, port)
        app.prepare_address(ip, port)
        app.run()
    except Exception as e:
        sys.stderr.write("[ERROR] Server stopped: {0}\n".format(str(e)))

def admin_cli():
    print "\n=== Tracker Admin CLI ==="
    print "Commands:"
    print "  list         - Show active peers"
    print "  channels     - Show all channels"
    print "  users        - Show registered users"
    print "  addpeer <user> <ip> <port> - Add peer manually"
    print "  createch <name> <creator>  - Create channel"
    print "  exit         - Shutdown tracker"
    print
    
    try:
        while True:
            # SỬA LỖI: Dùng raw_input() cho Python 2
            cmd = raw_input("Admin> ").strip()
            
            if cmd.lower() == 'exit':
                print "[Admin] Shutting down tracker..."
                os._exit(0)
            
            elif cmd.lower() == 'list':
                with peer_lock:
                    print "\n=== Active Peers (%d) ===" % len(active_peers)
                    if not active_peers:
                        print "  (Empty)"
                    for peer in active_peers:
                        print "  - %s" % peer
                    print
            
            elif cmd.lower() == 'users':
                with user_lock:
                    print "\n=== Registered Users (%d) ===" % len(users)
                    # Dùng iteritems() cho Python 2
                    for username, info in users.iteritems():
                        print "  - %s (created: %s)" % (username, info.get('created_at', 'unknown'))
                    print
                    
            elif cmd.lower() == 'channels':
                with channel_lock:
                    print "\n=== Channels (%d) ===" % len(channels)
                    # Dùng iteritems() cho Python 2
                    for channel_id, info in channels.iteritems():
                        print "  #%s" % channel_id
                        print "    Name: %s" % info['name']
                        print "    Members: %d - %s" % (len(info['members']), info['members'])
                        print "    Access: %s" % info['access']
                    print
                    
            elif cmd.startswith('addpeer'):
                parts = cmd.split()
                if len(parts) == 4:
                    username, ip = parts[1], parts[2]
                    try:
                        port = int(parts[3])
                        new_peer = {"username": username, "ip": ip, "port": port}
                        
                        with peer_lock:
                            if any(p.get('username') == username for p in active_peers):
                                print "[Admin] Error: Peer '%s' already exists" % username
                            else:
                                active_peers.append(new_peer)
                                print "[Admin] Added peer: %s" % new_peer
                    except ValueError:
                        print "[Admin] Error: Port must be a number"
                else:
                    print "[Admin] Usage: addpeer <user> <ip> <port>"
            
            elif cmd.startswith('createch'):
                parts = cmd.split()
                if len(parts) >= 3:
                    name, creator = parts[1], parts[2]
                    channel_id = name.lower().replace(' ', '-')
                    
                    with channel_lock:
                        if channel_id in channels:
                            print "[Admin] Error: Channel '%s' already exists" % name
                        else:
                            channels[channel_id] = {
                                "name": name,
                                "members": [creator],
                                "access": "public",
                                "created_at": datetime.now().isoformat(),
                                "description": "Created by admin",
                                "creator": creator
                            }
                            save_channels()
                            print "[Admin] Created channel: #%s" % channel_id
                else:
                    print "[Admin] Usage: createch <name> <creator>"
            
            elif cmd:
                print "[Admin] Unknown command: %s" % cmd
                
    except KeyboardInterrupt:
        print "\n[Admin] Ctrl+C received, shutting down..."
        os._exit(0)

if __name__ == "__main__":
    TRACKER_IP = "localhost"
    TRACKER_PORT = 9000
    
    load_users()
    load_channels()
    load_messages() 
    
    server_thread = threading.Thread(
        target=start_server,
        args=(TRACKER_IP, TRACKER_PORT)
    )
    server_thread.daemon = True
    server_thread.start()
    
    admin_cli()