import socket
import os
import re

# 目前505判斷只允許1.1版
'''
http://127.0.0.1:8080/?session_id=11027214&http_version=HTTP/1.1

http://127.0.0.1:8080/oldpage?session_id=11027214&http_version=HTTP/1.1
'''

'''指定Cookie 跟 HTTP 版本'''
VALID_SESSION_ID = '11027214'
HTTP_VERSION = 'HTTP/1.1'

'''做1024限制的處理 跟 截出headers的部分'''
def parse_request(client_socket):
    request_data = b""
    while True:
        data = client_socket.recv(1024)
        request_data += data
        if len(data) < 1024:
            break
    return request_data

def parse_headers(request):
    headers = {}
    request_lines = request.split('\r\n')
    for line in request_lines[1:]:
        if line == "":
            break
        header, value = line.split(":", 1)
        headers[header.strip()] = value.strip()
    return headers


'''Cookie驗證 跟 決定哪個方法'''
def handle_request(client_socket):
    request_data = parse_request(client_socket)
    request_lines = request_data.decode().split("\r\n") #method + URL + postman裡面的headers 
    #['GET /?session_id=11027214 HTTP/1.1', 'User-Agent: PostmanRuntime/7.40.0', 'Accept: */*', 
    # 'Postman-Token: fd802eb7-0ed1-4a6a-811e-3d0d1173de22', 'Host: 127.0.0.1:8080', 'Accept-Encoding: gzip, deflate, br', 
    # 'Connection: keep-alive', '', '']

    request_line = request_lines[0] #GET /?session_id=11027214 HTTP/1.1

    headers = parse_headers(request_data.decode())
    # parse_headers是把前面method跟URL，也就是request_line忽略，把後面所謂postman headers都存成dictionary
    method, path, version = request_line.split()

    if version != HTTP_VERSION:
        response = handle_505()
        client_socket.sendall(response.encode())
        client_socket.close()
        return

    if 'Cookie' not in headers:

        # /newpage.html?session_id=11027214 (path大概是長這樣)
        path = request_lines[0].split(' ')[1]

        # 抓session id
        if '?' in path: #有id
            path, query = path.split('?', 1)

            params = dict(param.split('=') for param in query.split('&'))
            session_id = params.get('session_id')

            # 檢查session id對不對
            # 如果不對，返回403
            if session_id != VALID_SESSION_ID:
                response = handle_401()
            #  如果session id是對的，執行要求
            else:
                if 'Content-Length' in headers:
                    content_length = int(headers['Content-Length'])
                    body = request_data.decode().split("\r\n\r\n", 1)[1]
                    while len(body) < content_length:
                        body += client_socket.recv(1024).decode()

                else:
                    body = ""

                if method == 'GET':
                    response = HTTP_request_GET(request_lines)
                elif method == 'POST':
                    response = HTTP_request_POST(request_lines, body.encode())
                elif method == 'PUT':
                    response = HTTP_request_PUT(request_lines, body.encode())
                elif method == 'DELETE':
                    response = HTTP_request_DELETE(request_lines)
                elif method == 'HEAD':
                    response = HTTP_request_HEAD(request_lines)
                else:
                    response = 'HTTP/1.1 400 Bad Request\r\nContent-Type: text/html\r\n\r\n<html><body><h1>400 Bad Request</h1></body></html>'

        else: # 沒id
            response = handle_401()
        
    else: # cookie已經存在

        # 如果cookie已經設好了，還是要再檢查如果輸入有心的錯誤session id，要返回403

        path = request_lines[0].split(' ')[1]

        # 看client端有沒有輸入session id，如果有的話:
        # 抓session id
        if '?' in path: #有id
            path, query = path.split('?', 1)

            params = dict(param.split('=') for param in query.split('&'))
            session_id = params.get('session_id')
            # 檢查session id對不對
            # 如果不對，返回403
            if session_id != VALID_SESSION_ID:
                response = handle_401()

            # 如果client 有輸入id 且 id 是對的
            else:
                # 允許執行
                if 'Content-Length' in headers:
                    content_length = int(headers['Content-Length'])
                    body = request_data.decode().split("\r\n\r\n", 1)[1]
                    while len(body) < content_length:
                        body += client_socket.recv(1024).decode()

                else:
                    body = ""

                if method == 'GET':
                    response = HTTP_request_GET(request_lines)
                elif method == 'POST':
                    response = HTTP_request_POST(request_lines, body.encode())
                elif method == 'PUT':
                    response = HTTP_request_PUT(request_lines, body.encode())
                elif method == 'DELETE':
                    response = HTTP_request_DELETE(request_lines)
                elif method == 'HEAD':
                    response = HTTP_request_HEAD(request_lines)
                else:
                    response = 'HTTP/1.1 400 Bad Request\r\nContent-Type: text/html\r\n\r\n<html><body><h1>400 Bad Request</h1></body></html>'

        # 如果client端沒輸入session id，就當作他是對的會員
        else:
            if 'Content-Length' in headers:
                content_length = int(headers['Content-Length'])
                body = request_data.decode().split("\r\n\r\n", 1)[1]
                while len(body) < content_length:
                    body += client_socket.recv(1024).decode()

            else:
                body = ""

            if method == 'GET':
                response = HTTP_request_GET(request_lines)
            elif method == 'POST':
                response = HTTP_request_POST(request_lines, body.encode())
            elif method == 'PUT':
                response = HTTP_request_PUT(request_lines, body.encode())
            elif method == 'DELETE':
                response = HTTP_request_DELETE(request_lines)
            elif method == 'HEAD':
                response = HTTP_request_HEAD(request_lines)
            else:
                response = 'HTTP/1.1 400 Bad Request\r\nContent-Type: text/html\r\n\r\n<html><body><h1>400 Bad Request</h1></body></html>'
    
    if version != HTTP_VERSION:
        response = handle_505()

    client_socket.sendall(response.encode())
    client_socket.close()


'''各種方法'''
def HTTP_request_GET(request):
    paths = request[0].split(' ')[1]
    version = request[0].split(' ')[2]
    session_id = None
    params = {} # 沒加會壞掉
    #version = None

    if '?' in paths:
        paths, query = paths.split('?', 1)
        params = dict(param.split('=') for param in query.split('&'))
        session_id = params.get('session_id')
        #version = params.get('http_version')

    if paths == '/':
        paths = 'index.html'
    else:
        paths = '.' + paths

    if version != HTTP_VERSION:
        return handle_505()

    if paths == './oldpage':  
        redirect_url = 'http://127.0.0.1:8080/newpage.html?session_id=11027214'
        response = 'HTTP/1.1 301 Moved Permanently\r\nLocation: {}\r\nContent-Type: text/html\r\n\r\n<html><body><h1>301 Moved Permanently</h1><p>This page has moved to <a href="{}">here</a>.</p></body></html>'.format(redirect_url, redirect_url)
        return response

    try:
        with open(paths, 'rb') as html_file:
            
            html_data = html_file.read()
            # data現在是binary，加進responsed要decode...

            # 用瀏覽器下載
            if 'download' in params and params['download'].lower() == 'true':
                response = 'HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\nContent-Length: {}\r\nSet-Cookie: session_id={}\r\n'.format(len(html_data),VALID_SESSION_ID)
                paths = os.path.basename(paths)
                response += f'Content-Disposition: attachment; filename = "{paths}"\r\n\r\n'
                response = response + html_data.decode()

            # 普通GET
            else:
                response = 'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: {}\r\nSet-Cookie: session_id={}\r\n\r\n'.format(len(html_data),VALID_SESSION_ID)
                response = response + html_data.decode()

        return response
    except FileNotFoundError:
        response = 'HTTP/1.1 404 Not Found\r\nContent-Type: text/html\r\n\r\n<html><body><h1>404 Not Found</h1></body></html>'
        return response

def HTTP_request_POST(request, body):
    path = request[0].split(' ')[1]
    version = request[0].split(' ')[2]
    session_id = None

    if '?' in path:
        path, query = path.split('?', 1)
        params = dict(param.split('=') for param in query.split('&'))
        session_id = params.get('session_id')

    if path == '/':
        path = './index.html'
    else:
        path = '.' + path

    if version != HTTP_VERSION:
        return handle_505()

    content_type = None
    # 抓Content type
    for header in request:
        if header.startswith('Content-Type:'):
            content_type = header.split(' ')[1]
            break

    # 檔案上傳
    if content_type is not None and 'multipart/form-data' in content_type:
        # form-data
        boundary = body.split(b'\r\n')[0]
        body_parts = body.split(boundary)
        file_content = body_parts[1].split(b'\r\n\r\n', 1)[1].rsplit(b'\r\n', 1)[0]
        try:
            with open(path, 'wb') as file:
                file.write(file_content)
            response = 'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nSet-Cookie: session_id={}\r\n\r\n<html><body><h1>POST Request Success</h1></body></html>'.format(VALID_SESSION_ID)
            response+=file_content.decode()
            return response
        except Exception as e:
            print(f"Error: {e}")
            response = 'HTTP/1.1 404 Not Found\r\nContent-Type: text/html\r\n\r\n<html><body><h1>404 Not Found</h1></body></html>'
            return response
        
    # 文字形式傳的
    else:
        # raw
        try:
            with open(path, 'wb') as file:
                file.write(body)
                
            response = 'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nSet-Cookie: session_id={}\r\n\r\n<html><body><h1>POST Request Success</h1></body></html>'.format(VALID_SESSION_ID)
            response+=body.decode()
            return response
        except Exception as e:
            print(f"Error: {e}")
            response = 'HTTP/1.1 404 Not Found\r\nContent-Type: text/html\r\n\r\n<html><body><h1>404 Not Found</h1></body></html>'
            return response

def HTTP_request_PUT(request, body):
    path = request[0].split(' ')[1]
    version = request[0].split(' ')[2]
    session_id = None

    if '?' in path:
        path, query = path.split('?', 1)
        params = dict(param.split('=') for param in query.split('&'))
        session_id = params.get('session_id')
        #version = params.get('http_version')

    if path == '/':
        path = './index.html'
    else:
        path = '.' + path

    if version != HTTP_VERSION:
        return handle_505()

    try:
        with open(path, 'r') as html_file:
            html_data = html_file.read()
        with open(path, 'w', encoding='utf-8') as file:
            # body還是binary 要decode()
            file.write(body.decode())  # 解码后写入文件

        response = 'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nSet-Cookie: session_id={}\r\n\r\n<html><body><h1>POST Request Success</h1></body></html>'.format(VALID_SESSION_ID)
        # 檔案用r開 不用decode
        response+=html_data
        return response

    except Exception as e:
        print(f"Error: {e}")
        response = 'HTTP/1.1 404 Not Found\r\nContent-Type: text/html\r\n\r\n<html><body><h1>404 Not Found</h1></body></html>'

        return response

def HTTP_request_HEAD(request):
    path = request[0].split(' ')[1]
    version = request[0].split(' ')[2]
    session_id = None
    
    '''index = 0
    res_headers = request[1]
    for header in request:
        if index != 0 and index != 1:
            res_headers = res_headers + '\r\n' + header
        index+=1'''

    if '?' in path:
        path, query = path.split('?', 1)
        params = dict(param.split('=') for param in query.split('&'))
        session_id = params.get('session_id')
        #version = params.get('http_version')
    
    if path == '/':
        path = 'index.html'
    else:
        path = '.' + path

    if version != HTTP_VERSION:
        return handle_505()

    if os.path.exists(path):
        with open(path, 'rb') as html_file:
            html_data = html_file.read()

        #response = 'HTTP/1.1 200 OK\r\n' + res_headers
        response = 'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: {}\r\nSet-Cookie: session_id={}\r\n\r\n'.format(len(html_data),VALID_SESSION_ID)
    else:
        response = 'HTTP/1.1 404 Not Found\r\nContent-Type: text/html\r\n\r\n'

    return response

def HTTP_request_DELETE(request):
    path = request[0].split(' ')[1]
    version = request[0].split(' ')[2]
    session_id = None

    if '?' in path:
        path, query = path.split('?', 1)
        params = dict(param.split('=') for param in query.split('&'))
        session_id = params.get('session_id')
        #version = params.get('http_version')

    if path == '/':
        path = 'index.html'
    else:
        path = '.' + path

    if version != HTTP_VERSION:
        return handle_505()

    try:
        if os.path.exists(path):
            os.remove(path)
            response = 'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nSet-Cookie: session_id={}\r\n\r\n<html><body><h1>DELETE Request Success</h1></body></html>'.format(VALID_SESSION_ID)
            return response
        else:
            response = 'HTTP/1.1 404 Not Found\r\nContent-Type: text/html\r\n\r\n<html><body><h1>404 Not Found</h1></body></html>'
            return response
    except Exception as e:
        print(f"Error: {e}")
        response = 'HTTP/1.1 500 Internal Server Error\r\nContent-Type: text/html\r\n\r\n<html><body><h1>500 Internal Server Error</h1></body></html>'

        return response


'''錯誤處理'''
def handle_505():
    return 'HTTP/1.1 505 HTTP Version Not Supported\r\nContent-Type: text/html\r\n\r\n'

def handle_401():
    return 'HTTP/1.1 401 Unauthorized\r\nContent-Type: text/html\r\n\r\n'


'''啟動server給client端連'''
def run_server(host='127.0.0.1', port=8080):
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.bind((host, port))
    server_socket.listen(5)
    print(f'Server running on http://{host}:{port}')

    while True:
        client_socket, client_address = server_socket.accept()
        handle_request(client_socket)

if __name__ == '__main__':
    run_server()
