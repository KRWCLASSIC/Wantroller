from flask import Flask, send_file, request, jsonify
import importlib.util
import requests
import tempfile
import random
import string
import sys
import os

app = Flask(__name__)

# Configuration for IRC
IRC_SERVER = "irc.rizon.net"
IRC_PORT = 6667
IRC_CHANNEL = "#wantrollertesting"

# Global to store downloaded ircarus.py path and IRC client instance
temp_irc_lib_path = None
irc_client_instance = None

def generate_random_nick(length=8):
    return random.choice(string.ascii_letters) + ''.join(
        random.choices(string.ascii_letters + string.digits, k=length-1)
    )

def download_irc_lib_for_ui(url):
    global temp_irc_lib_path
    try:
        r = requests.get(url, timeout=5)
        r.raise_for_status()
        
        irc_lib_content = r.text

        # Save to a different temp folder/prefix to avoid conflicts with extension.py
        temp_name = "wantroller_ircarus_" + ''.join(random.choices(string.ascii_lowercase + string.digits, k=6)) + ".py"
        temp_irc_path = os.path.join(tempfile.gettempdir(), temp_name)
        with open(temp_irc_path, "w", encoding="utf-8") as f:
            f.write(irc_lib_content)
        print(f"[wantrollerUI] IRCarusEngine downloaded to {temp_irc_path}")
        temp_irc_lib_path = temp_irc_path
        return temp_irc_path
    except Exception as e:
        print(f"[wantrollerUI] Failed to download IRCarusEngine: {e}")
        return None

def init_irc_client():
    global irc_client_instance
    if not temp_irc_lib_path:
        print("[wantrollerUI] IRCarusEngine not downloaded, cannot initialize IRC client.")
        return

    # Dynamically import the downloaded ircarus.py
    spec = importlib.util.spec_from_file_location("ircarus", temp_irc_lib_path)
    ircarus = importlib.util.module_from_spec(spec)
    sys.modules["ircarus"] = ircarus
    spec.loader.exec_module(ircarus)

    from ircarus import IRCarusClient # type: ignore

    random_nick = generate_random_nick()
    irc_client_instance = IRCarusClient(IRC_SERVER, IRC_PORT, IRC_CHANNEL, nick=random_nick)
    irc_client_instance.connect()
    irc_client_instance.start_keep_alive()
    irc_client_instance.run_in_background() # Run the reactor in background thread

    irc_client_instance.connected.wait(10) # Wait for connection for up to 10 seconds
    if irc_client_instance.connected.is_set():
        print("[wantrollerUI] Successfully connected to IRC.")
        # No message callback needed for this bot, as it only sends commands
    else:
        print("[wantrollerUI] Failed to connect to IRC.")

@app.route('/')
def serve_ui():
    return send_file('ui.html')

@app.route('/irc_command', methods=['POST'])
def handle_irc_command():
    data = request.get_json()
    command = data.get('command')
    if not command:
        return jsonify({"status": "error", "message": "No command provided"}), 400
    
    if irc_client_instance and irc_client_instance.connected.is_set():
        irc_client_instance.send_message(command, target=IRC_CHANNEL)
        print(f"[wantrollerUI] Sent IRC command: {command}")
        return jsonify({"status": "success", "message": f"Command '{command}' sent to IRC."})
    else:
        return jsonify({"status": "error", "message": "IRC client not connected."}), 500


if __name__ == '__main__':
    irc_lib_url = "https://raw.githubusercontent.com/KRWCLASSIC/IRCarusEngine/main/ircarus.py"
    downloaded_path = download_irc_lib_for_ui(irc_lib_url)
    if downloaded_path:
        init_irc_client()
    app.run(host='0.0.0.0', port=5001) # Running on a different port than Lantroller server