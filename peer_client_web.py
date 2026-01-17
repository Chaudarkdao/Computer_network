# -*- coding: utf-8 -*-
import socket
import threading
import requests
import json
import time
import sys
import webbrowser
from getpass import getpass

import SimpleHTTPServer
import SocketServer

from websocket_server import WebsocketServer

# --- Cấu hình ---
TRACKER_URL = "http://localhost:9000"
PEER_HOST = "localhost" 

HTTP_PORT = 0 

WS_PORT = 0 


my_username = None
my_peer_port = 0 
g_http_port = 0 
g_ws_port = 0 
peer_list = {} 
connected_peers = {} 
session = requests.Session() 
lock = threading.Lock()
g_websocket_server = None 
g_websocket_ui = None 



def handle_peer_connection(conn, addr):
    """Xử lý tin nhắn P2P (TCP) đến từ một peer khác."""
    global g_websocket_server, g_websocket_ui
    try:
        while True:
            data = conn.recv(1024)
            if not data:
                break
            
            try:
                message_data = json.loads(data.decode('utf-8'))
                print "[P2P-RECV] Nhận (TCP):", message_data
                if g_websocket_server and g_websocket_ui:
                   
                    g_websocket_server.send_message(g_websocket_ui, json.dumps(message_data))


            except json.JSONDecodeError:
                print "[P2P-RECV] Nhận được dữ liệu rác từ {0}".format(addr)
            except Exception as e:
                print "[P2P-RECV] Lỗi xử lý tin nhắn: {0}".format(e)

    except ConnectionResetError:
        print "[P2P-SERVER] Peer {0} đã ngắt kết nối.".format(addr)
    except Exception as e:
        print "[P2P-SERVER] Lỗi kết nối {0}: {1}".format(addr, e)
    finally:
        conn.close()
        with lock:
            peer_to_remove = None
            for username, sock in connected_peers.iteritems():
                if sock == conn:
                    peer_to_remove = username
                    break
            if peer_to_remove:
                del connected_peers[peer_to_remove]
                print "[P2P-SERVER] Đã đóng kết nối với {0}.".format(peer_to_remove)

def start_peer_server():
    """Khởi động P2P server (TCP) để lắng nghe peer khác."""
    global my_peer_port
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.bind((PEER_HOST, 0))
    my_peer_port = server_socket.getsockname()[1] 
    server_socket.listen(10)
    print "[P2P-SERVER] Đang lắng nghe P2P (TCP) trên port: {0}".format(my_peer_port)

    try:
        while True:
            conn, addr = server_socket.accept()
            print "[P2P-SERVER] Chấp nhận kết nối P2P (TCP) từ: {0}".format(addr)
            
           
            t = threading.Thread(target=handle_peer_connection, args=(conn, addr))
            t.daemon = True
            t.start()
            
    except Exception as e:
        print "[P2P-SERVER] Lỗi: {0}".format(e)

def login_to_tracker():
    """Đăng nhập với Tracker Server."""
    global my_username
    while True:
        print "\n--- Đăng nhập Client P2P ---"
        username = raw_input("Tên đăng nhập: ").strip()
        password = getpass("Mật khẩu: ").strip()
        
        if not username or not password:
            print "Tên đăng nhập và mật khẩu không được trống."
            continue
        try:
            payload = {'username': username, 'password': password}
            res = session.post("{0}/login".format(TRACKER_URL), data=payload, allow_redirects=False)

            if "Login Successful" in res.text or res.status_code == 200:
                print "Đăng nhập thành công!"
                my_username = username
                break
            elif "Invalid username or password" in res.text:
                print "Sai tên đăng nhập hoặc mật khẩu."
            else:
                print "Lỗi đăng nhập không xác định (Status: {0}).".format(res.status_code)
        except requests.ConnectionError:
            print "Lỗi: Không thể kết nối đến Tracker Server tại {0}.".format(TRACKER_URL)
            sys.exit(1)
        except Exception as e:
            print "Lỗi khi đăng nhập: {0}".format(e)

def submit_info_to_tracker():
    """Báo danh (IP/Port) cho Tracker."""
    if not my_username or my_peer_port == 0:
        print "[TRACKER] Lỗi: Phải đăng nhập và khởi động P2P server trước."
        return
    payload = {'username': my_username, 'ip': PEER_HOST, 'port': my_peer_port}
    try:
        res = session.post("{0}/submit-info".format(TRACKER_URL), data=payload)
        if "Peer Information Submitted" in res.text:
            print "[TRACKER] Báo danh thành công: {0} @ {1}:{2}".format(my_username, PEER_HOST, my_peer_port)
        else:
            print "[TRACKER] Báo danh thất bại."
    except Exception as e:
        print "[TRACKER] Lỗi khi báo danh: {0}".format(e)

def refresh_peers():
    """Lấy danh sách peer từ Tracker và kết nối P2P (TCP)."""
    global peer_list, connected_peers, g_websocket_server, g_websocket_ui
    print "[PEERS] Đang làm mới danh sách peer..."
    try:
        res = session.get("{0}/api/get-peers".format(TRACKER_URL))
        if res.status_code == 401:
            print "[PEERS] Lỗi: Phiên đăng nhập hết hạn."
            return
        
        data = res.json()
        if data.get('status') != 'success':
            print "[PEERS] Không thể lấy danh sách peer: {0}".format(data.get('message'))
            return
            
        new_peer_list = {}
        for p in data.get('peers', []):
            new_peer_list[p['username']] = {"ip": p['ip'], "port": int(p['port'])}
        
        with lock:
            peer_list = new_peer_list
            
        print "[PEERS] Tìm thấy {0} peer khác.".format(len(peer_list))
        
     
        if g_websocket_server and g_websocket_ui:
            g_websocket_server.send_message(g_websocket_ui, json.dumps({
                "type": "peer_list",
                "peers": data.get('peers', [])
            }))
 
        
        with lock:
            for username, info in peer_list.iteritems():
                if username not in connected_peers:
                    try:
                        print "[PEERS] Đang kết nối P2P (TCP) đến {0} ({1}:{2})...".format(username, info['ip'], info['port'])
                        peer_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        peer_socket.connect((info['ip'], info['port']))
                        connected_peers[username] = peer_socket
                        print "[PEERS] Đã kết nối P2P (TCP) với {0}.".format(username)
                        
                       
                        t_conn = threading.Thread(target=handle_peer_connection, args=(peer_socket, username))
                        t_conn.daemon = True
                        t_conn.start()
                        
                    except Exception as e:
                        print "[PEERS] Không thể kết nối P2P (TCP) với {0}: {1}".format(username, e)
    except Exception as e:
        print "[PEERS] Lỗi nghiêm trọng khi làm mới peer: {0}".format(e)

def broadcast_message(channel_id, message_text):
    """Gửi tin nhắn P2P (TCP) đến tất cả các peer đang kết nối."""
    if not message_text:
        return
    payload = {
        "type": "channel_message",
        "channel": channel_id,
        "sender": my_username,
        "content": message_text
    }
    json_payload = json.dumps(payload)
    
    peers_to_remove = []
    with lock:
        if not connected_peers:
            print "[P2P-SEND] Không có peer nào để gửi tin nhắn."
            return
        print "[P2P-SEND] Đang broadcast (TCP) đến {0} peer(s)...".format(len(connected_peers))
        for username, sock in connected_peers.iteritems():
            try:
                sock.sendall(json_payload.encode('utf-8'))
            except Exception as e:
                print "[P2P-SEND] Lỗi khi gửi (TCP) đến {0}: {1}. Đã xóa.".format(username, e)
                peers_to_remove.append(username)
        for username in peers_to_remove:
            del connected_peers[username]
    print "[P2P-SEND] Gửi (TCP) xong."



def start_http_server():
    """Chạy web server (HTTP) để host file web_chat.html."""
    global g_http_port 
    try:
        Handler = SimpleHTTPServer.SimpleHTTPRequestHandler
        
        httpd = SocketServer.TCPServer(("", HTTP_PORT), Handler) 
        
        
        g_http_port = httpd.server_address[1] 
        
        print "[HTTP-SERVER] Đang phục vụ Web UI tại: http://{0}:{1}/web_chat.html".format(PEER_HOST, g_http_port)
        httpd.serve_forever()
    except Exception as e:
        print "[HTTP-SERVER] Lỗi: {0}.".format(e)


def on_new_client(client, server):
    global g_websocket_ui
    g_websocket_ui = client # Lưu lại kết nối của UI
    print "[WS-SERVER] Giao diện Web UI đã kết nối (ID: {0}).".format(client['id'])
    server.send_message(client, json.dumps({"message": "Đã kết nối với P2P Bridge!"}))


def on_message_received(client, server, message):
    try:
        data = json.loads(message)
        print "[WS-RECV] Nhận (WS) từ UI:", data
        

        if data.get('type') == 'chat':

            broadcast_message(data.get('channel'), data.get('content'))

        elif data.get('type') == 'refresh':

            t_refresh = threading.Thread(target=refresh_peers)
            t_refresh.daemon = True
            t_refresh.start()
            
    except Exception as e:
        print "[WS-RECV] Lỗi xử lý tin nhắn từ UI: {0}".format(e)

# --- Khởi chạy ---
if __name__ == "__main__":

    login_to_tracker()

    t_p2p_server = threading.Thread(target=start_peer_server)
    t_p2p_server.daemon = True
    t_p2p_server.start()
    

    t_http_server = threading.Thread(target=start_http_server)
    t_http_server.daemon = True
    t_http_server.start()

    while my_peer_port == 0:
        time.sleep(0.1)

    while g_http_port == 0:
        time.sleep(0.1)

    submit_info_to_tracker()

    try:

        g_websocket_server = WebsocketServer(port=WS_PORT, host='127.0.0.1')
        g_websocket_server.set_fn_new_client(on_new_client)
        g_websocket_server.set_fn_message_received(on_message_received)
        

        g_ws_port = g_websocket_server.server_address[1]
        print "[WS-SERVER] Đang khởi động WebSocket Bridge tại: ws://127.0.0.1:{0}".format(g_ws_port)


        time.sleep(0.5) 
        try:

            url_to_open = "http://{0}:{1}/web_chat.html?ws_port={2}".format(PEER_HOST, g_http_port, g_ws_port)
            webbrowser.open_new_tab(url_to_open)
        except Exception as e:
            print "[BROWSER] Không thể tự động mở trình duyệt. Vui lòng tự mở link:"
            print "==> {0}".format(url_to_open)


        g_websocket_server.run_forever()
        
    except Exception as e:
        print "[WS-SERVER] Lỗi: {0}. Có thể port {1} đã được sử dụng.".format(e, WS_PORT)
        print "Vui lòng đóng client (Ctrl+C) và chạy lại."
        while True: 
            time.sleep(1)