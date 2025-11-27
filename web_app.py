import cv2
import requests
from deepface import DeepFace
import time
import os
import threading
from flask import Flask, Response, render_template_string, request, redirect, url_for
import shutil
import glob

# --- CONFIGURAÇÕES (Idênticas ao seu script anterior) ---
MODELO_DE_IA = "ArcFace"
METRICA_DISTANCIA = "cosine"
DETECTOR_BACKEND = "retinaface"
LIMIAR_DISTANCIA = 0.40 
caminho_db = "db"
ip_esp32 = "http://10.129.61.12" # CONFIRME SE ESTE IP DO ESP32 ESTÁ CORRETO
INDICE_CAMERA = 1
# ---------------------------------------------------------

# --- INICIALIZAÇÃO DO SERVIDOR WEB (Flask) ---
app = Flask(__name__)
# Define o caminho da pasta de upload (que é o nosso banco de dados)
app.config['UPLOAD_FOLDER'] = caminho_db
# Garante que a pasta 'db' exista
os.makedirs(caminho_db, exist_ok=True)
# -----------------------------------------------

# Variável de estado global (simples)
status_led = "desligado"

# --- FUNÇÕES DE SUPORTE ---

def send_esp32_command(url):
    """
    Executa a requisição HTTP em uma thread separada
    para não bloquear o loop de processamento de vídeo.
    """
    try:
        requests.get(url, timeout=2.5)
        print(f"Comando enviado para: {url}")
    except requests.exceptions.RequestException as e:
        print(f"ERRO ao enviar comando para o ESP32: {e}")

def find_and_delete_pickle():
    """
    Encontra e deleta o arquivo .pkl de índice do DeepFace 
    para forçar a recriação do índice.
    """
    pkl_files = glob.glob(os.path.join(caminho_db, "*.pkl"))
    for pkl_file in pkl_files:
        try:
            os.remove(pkl_file)
            print(f"Arquivo de índice removido: {pkl_file}")
        except Exception as e:
            print(f"Erro ao remover o arquivo de índice: {e}")

# --- FUNÇÃO DE GERAÇÃO DE VÍDEO ---

def generate_frames():
    """
    Esta função é o "loop principal". 
    Ela captura vídeo, processa-o e o "serve" como um stream M-JPEG.
    """
    global status_led # Permite modificar a variável global
    
    print("Iniciando a câmera...")
    cap = cv2.VideoCapture(INDICE_CAMERA)
    if not cap.isOpened():
        print(f"ERRO CRÍTICO: Não foi possível abrir a câmera no índice {INDICE_CAMERA}")
        return

    print("Câmera conectada. O stream de vídeo está pronto no /video_feed")
    
    while True:
        ret, frame = cap.read()
        if not ret:
            print("Erro ao receber o frame, tentando reconectar...")
            cap.release()
            cap = cv2.VideoCapture(INDICE_CAMERA)
            time.sleep(1)
            continue
        
        acesso_permitido_neste_frame = False
        
        # Verifica se há rostos cadastrados no DB
        try:
            known_faces_dirs = [d for d in os.listdir(caminho_db) if os.path.isdir(os.path.join(caminho_db, d))]
        except FileNotFoundError:
            known_faces_dirs = []
        
        try:
            if len(known_faces_dirs) > 0:
                # --- Se temos rostos no DB, tentamos RECONHECER ---
                dfs = DeepFace.find(
                    img_path=frame,
                    db_path=caminho_db,
                    model_name=MODELO_DE_IA,
                    distance_metric=METRICA_DISTANCIA,
                    detector_backend=DETECTOR_BACKEND,
                    enforce_detection=False,
                    silent=True
                )

                if not dfs[0].empty:
                    for index, row in dfs[0].iterrows():
                        distancia, identidade = row['distance'], row['identity']
                        x, y, w, h = row['source_x'], row['source_y'], row['source_w'], row['source_h']
                        
                        if distancia < LIMIAR_DISTANCIA:
                            acesso_permitido_neste_frame = True
                            nome_identidade = os.path.splitext(os.path.basename(identidade))[0]
                            texto, cor = f"{nome_identidade} ({distancia:.2f})", (0, 255, 0)
                        else:
                            texto, cor = "Desconhecido", (0, 0, 255)
                        
                        cv2.rectangle(frame, (x, y), (x+w, y+h), cor, 2)
                        cv2.putText(frame, texto, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, cor, 2)
            
            else:
                 # --- Se o DB está vazio, apenas DETECTAMOS rostos (sem reconhecer) ---
                detected_faces = DeepFace.extract_faces(
                    img_path=frame, 
                    detector_backend=DETECTOR_BACKEND, 
                    enforce_detection=False,
                    silent=True
                )
                for face in detected_faces:
                    # 'facial_area' é um dicionário, então acessamos 'x', 'y', 'w', 'h'
                    x, y, w, h = face['facial_area']['x'], face['facial_area']['y'], face['facial_area']['w'], face['facial_area']['h']
                    cv2.rectangle(frame, (x, y), (x+w, y+h), (128, 128, 128), 2)
                    cv2.putText(frame, "DB Vazio", (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (128, 128, 128), 2)

        except Exception as e:
            print(f"Erro na análise do DeepFace: {e}")
            pass # Ignora frames onde nenhum rosto é detectado
            
        # --- Início da Lógica de Comando (copiada do seu script) ---
        if acesso_permitido_neste_frame:
            if status_led == "desligado":
                print("ROSTO VÁLIDO ENCONTRADO -> ACESSO PERMITIDO")
                threading.Thread(target=send_esp32_command, args=(f"{ip_esp32}/led/on",), daemon=True).start()
                status_led = "ligado"
        else:
            if status_led == "ligado":
                print("Nenhum rosto válido detectado -> ACESSO REVOGADO")
                threading.Thread(target=send_esp32_command, args=(f"{ip_esp32}/led/off",), daemon=True).start()
                status_led = "desligado"
        # --- Fim da Lógica de Comando ---

        # --- Codificação para o Navegador ---
        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue
            
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

# --- ROTAS DA APLICAÇÃO WEB (FLASK) ---

@app.route('/')
def index():
    """
    Página principal (Dashboard) para gerenciar os rostos.
    Mostra os rostos cadastrados e um formulário para adicionar novos.
    """
    # Lê os nomes das pastas dentro de 'db', que são os nossos usuários
    try:
        usuarios = [d for d in os.listdir(caminho_db) if os.path.isdir(os.path.join(caminho_db, d))]
    except FileNotFoundError:
        usuarios = []
    
    # Este é um HTML "inline" que será enviado ao navegador.
    # Usamos render_template_string para processar as variáveis.
    html_page = """
    <!doctype html>
    <html lang="pt-br">
    <head>
        <meta charset="utf-g">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>Dashboard - Reconhecimento Facial</title>
        <style>
            body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; background-color: #f4f7f6; color: #333; margin: 0; padding: 20px; }
            .container { max-width: 800px; margin: 40px auto; padding: 20px; background-color: #fff; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.05); }
            h1, h2 { color: #1a1a1a; }
            a { color: #007bff; text-decoration: none; }
            a:hover { text-decoration: underline; }
            .video-link { display: inline-block; padding: 12px 20px; background-color: #007bff; color: #fff; border-radius: 5px; font-weight: bold; margin: 20px 0; }
            .video-link:hover { background-color: #0056b3; }
            .user-list { list-style: none; padding: 0; }
            .user-item { display: flex; justify-content: space-between; align-items: center; padding: 10px; border-bottom: 1px solid #eee; }
            .user-item:last-child { border-bottom: none; }
            .user-name { font-weight: 500; }
            .delete-btn { color: #dc3545; font-size: 0.9em; }
            form { margin-top: 20px; padding: 20px; background-color: #fdfdfd; border: 1px solid #eee; border-radius: 8px; }
            form > div { margin-bottom: 15px; }
            label { display: block; margin-bottom: 5px; font-weight: 500; }
            input[type="text"], input[type="file"] { width: 100%; padding: 8px; box-sizing: border-box; border: 1px solid #ccc; border-radius: 4px; }
            button { padding: 10px 15px; background-color: #28a745; color: white; border: none; border-radius: 5px; cursor: pointer; font-size: 1em; }
            button:hover { background-color: #218838; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Dashboard de Reconhecimento Facial</h1>
            <a href="{{ url_for('live_view') }}" class="video-link" target="_blank">Abrir Teste Ao Vivo</a>
            
            <h2>Cadastrar Novo Rosto</h2>
            <form action="{{ url_for('add_face') }}" method="post" enctype="multipart/form-data">
                <div>
                    <label for="name">Nome da Pessoa:</label>
                    <input type="text" id="name" name="name" required>
                </div>
                <div>
                    <label for="file">Foto de Referência (com rosto visível):</label>
                    <input type="file" id="file" name="file" accept="image/jpeg, image/png" required>
                </div>
                <button type="submit">Cadastrar Rosto</button>
            </form>

            <h2>Rostos Cadastrados ({{ usuarios|length }})</h2>
            <ul class="user-list">
                {% if usuarios|length == 0 %}
                    <li class="user-item">Nenhum rosto cadastrado ainda.</li>
                {% endif %}
                {% for usuario in usuarios %}
                    <li class="user-item">
                        <span class="user-name">{{ usuario }}</span>
                        <a href="{{ url_for('delete_face', name=usuario) }}" class="delete-btn" onclick="return confirm('Tem certeza que deseja remover {{ usuario }}?');">Remover</a>
                    </li>
                {% endfor %}
            </ul>
        </div>
    </body>
    </html>
    """
    return render_template_string(html_page, usuarios=usuarios)

@app.route('/live')
def live_view():
    """Página que exibe o stream de vídeo ao vivo."""
    html_page = """
    <html>
        <head>
            <title>Sistema de Reconhecimento Facial</title>
            <style>
                body { font-family: Arial, sans-serif; background-color: #282c34; color: white; text-align: center; }
                h1 { margin-top: 20px; }
                img { margin-top: 20px; border: 3px solid #61dafb; border-radius: 8px; width: 80%; max-width: 960px; }
            </style>
        </head>
        <body>
            <h1>Teste de Reconhecimento Ao Vivo</h1>
            <img src="{{ url_for('video_feed') }}">
        </body>
    </html>
    """
    return render_template_string(html_page)

@app.route('/video_feed')
def video_feed():
    """A rota que serve os frames de vídeo gerados."""
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/add_face', methods=['POST'])
def add_face():
    """Lida com o upload do novo rosto."""
    if 'file' not in request.files or 'name' not in request.form:
        return "Erro: Formulário incompleto.", 400
    
    file = request.files['file']
    name = request.form['name'].strip().replace(" ", "_") # Limpa o nome para ser seguro
    
    if file.filename == '' or name == '':
        return "Erro: Nome ou arquivo não podem ser vazios.", 400

    if file:
        # Cria a pasta do usuário (ex: db/lucas)
        user_folder = os.path.join(app.config['UPLOAD_FOLDER'], name)
        os.makedirs(user_folder, exist_ok=True)
        
        # Salva o arquivo de imagem
        # Usamos um nome de arquivo padrão para simplificar
        file.save(os.path.join(user_folder, "referencia.jpg"))
        
        # CRUCIAL: Limpa o índice do DeepFace para forçar a recriação
        find_and_delete_pickle()
        
        print(f"Novo usuário cadastrado: {name}")

    return redirect(url_for('index'))

@app.route('/delete_face/<name>')
def delete_face(name):
    """Lida com a deleção de um rosto."""
    user_folder = os.path.join(app.config['UPLOAD_FOLDER'], name)
    
    if os.path.isdir(user_folder):
        try:
            # shutil.rmtree deleta a pasta e todo o seu conteúdo
            shutil.rmtree(user_folder)
            
            # CRUCIAL: Limpa o índice do DeepFace para forçar a recriação
            find_and_delete_pickle()
            
            print(f"Usuário removido: {name}")
        except Exception as e:
            print(f"Erro ao deletar pasta {name}: {e}")
            
    return redirect(url_for('index'))

# --- Inicia o Servidor Web ---
if __name__ == '__main__':
    print("Iniciando o servidor Flask...")
    # 'host=0.0.0.0' torna o servidor acessível por outros dispositivos na sua rede
    # 'threaded=True' permite que o Flask lide com múltiplas requisições
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)