# Sistema de Controle de Acesso Facial com IA e IoT

> Um sistema completo de segurança biométrica que utiliza Inteligência Artificial para reconhecimento facial em tempo real e Internet das Coisas (IoT) para o controle físico de acesso.

O projeto integra uma aplicação web em **Python (Flask)** com processamento acelerado por **GPU** e um microcontrolador **ESP32** para acionamento de uma fechadura solenóide.

## 📋 Índice
* [Sobre o Projeto](#-sobre-o-projeto)
* [Arquitetura do Sistema](#-arquitetura-do-sistema)
* [Hardware Necessário](#-hardware-necessário)
* [Pré-requisitos de Software](#-pré-requisitos-de-software)
* [Instalação e Configuração](#-instalação-e-configuração)
* [Como Usar](#-como-usar)
* [Solução de Problemas](#-solução-de-problemas)
* [Tecnologias Utilizadas](#-tecnologias-utilizadas)

---

## 📖 Sobre o Projeto

Este projeto foi desenvolvido com o objetivo de criar uma solução de controle de acesso acessível, porém robusta e segura. Ele substitui chaves e cartões tradicionais pelo rosto do usuário.

**Principais Funcionalidades:**

* **Reconhecimento Facial em Tempo Real:** Utiliza a biblioteca `DeepFace` com o modelo *ArcFace* para alta precisão.
* **Aceleração por GPU:** Processamento de vídeo otimizado usando NVIDIA CUDA, permitindo fluidez sem lag.
* **Dashboard Web:** Interface amigável para cadastro e remoção de usuários, sem necessidade de mexer no código.
* **Detecção de "Vivo":** Integração com câmera USB (ou smartphone via DroidCam).
* **Controle IoT:** Comunicação via Wi-Fi com um ESP32 para acionar uma fechadura física.
* **Segurança:** Limiar de confiança ajustável para evitar falsos positivos.

---

## 🏗 Arquitetura do Sistema

O sistema é dividido em dois módulos principais que se comunicam via HTTP:

1.  **O Servidor (Cérebro):** Um computador rodando uma aplicação Python/Flask. Ele captura o vídeo, detecta rostos, extrai as características biométricas e compara com o banco de dados local.
2.  **O Cliente IoT (Músculo):** Um ESP32 conectado à mesma rede Wi-Fi. Ele atua como um servidor web simples que escuta comandos (`/led/on`) para acionar um relé e destravar a porta.

```mermaid
graph LR
    A[Câmera USB] -->|Vídeo| B(Aplicação Python/Flask)
    B -->|Processamento IA| C{Rosto Reconhecido?}
    C -- Sim --> D[Envia HTTP GET]
    D -->|Wi-Fi| E[ESP32]
    E -->|Sinal Digital| F[Módulo Relé]
    F -->|12V/5V| G[Fechadura Solenóide]
    C -- Não --> H[Acesso Negado]
````
🛠 Hardware Necessário
Para o Módulo de Controle (IoT)
Placa de Desenvolvimento ESP32: O cérebro do hardware.

Módulo Relé de 1 ou 2 Canais (5V): Para isolar e controlar a fechadura.

Fechadura Solenóide 5V ou 12V: O mecanismo de trava.

Fonte de Alimentação Externa: Obrigatória para o solenóide (ex: Carregador 5V 2A).

Protoboard e Jumpers: Para as conexões.

LED e Resistor 220Ω (Opcional): Para feedback visual.

Para o Servidor
Computador: Com placa de vídeo NVIDIA (recomendado para performance).

Webcam: Ou smartphone com DroidCam.

💻 Pré-requisitos de Software
Este projeto requer um ambiente específico para garantir a compatibilidade da aceleração por GPU.

Sistema Operacional: Windows 10 ou 11.

Python: Versão 3.10.x (Crucial para compatibilidade com TF 2.10).

Drivers NVIDIA: Drivers de GPU atualizados.

CUDA Toolkit: Versão 11.2.

cuDNN: Versão 8.1.

🚀 Instalação e Configuração
1. Configuração do Hardware (ESP32)
Conecte o Relé ao ESP32:

VCC -> VIN (5V)

GND -> GND

IN1 -> D27 (ou outro pino configurado)

Conecte o Solenóide e a Fonte Externa ao Relé (siga o esquema de ligação COM e NO).

Edite o arquivo esp32_solenoide.ino com seu SSID e Senha do Wi-Fi.

Carregue o código para o ESP32 usando a Arduino IDE.

Abra o Monitor Serial e anote o Endereço IP exibido (ex: 192.168.3.100).

2. Configuração do Software (PC)
Clone este repositório:

Bash

# git clone [https://github.com/lucas-viana/Sistema-Reconhecimento-Facial.git](https://github.com/lucas-viana/Sistema-Reconhecimento-Facial.git)
cd seu-projeto-facial
Crie um Ambiente Virtual (Obrigatório):

Bash

python -m venv venv
.\venv\Scripts\Activate
Instale as Dependências (A ordem é importante):

Bash

# Instala o motor principal (TensorFlow GPU)
pip install tensorflow-gpu==2.10.0

# Instala as dependências específicas compatíveis
pip install protobuf==3.20.3
pip install deepface==0.0.79
pip install opencv-python flask
Configure o IP:

Abra o arquivo web_app.py.

Encontre a variável ip_esp32.

Atualize com o IP que você anotou do seu ESP32.

🎮 Como Usar
Inicie a Aplicação: Com o ambiente virtual ativo e a câmera conectada:

Bash

python web_app.py
Acesse o Dashboard: Abra seu navegador e vá para: http://localhost:5000

Cadastre um Usuário:

No Dashboard, digite um nome.

Faça upload de uma foto clara do rosto da pessoa.

Clique em "Cadastrar Rosto".

Teste o Sistema:

Clique em "Abrir Teste Ao Vivo" ou vá para http://localhost:5000/live.

Aponte a câmera para o seu rosto.

Se reconhecido, você verá um quadrado verde e a mensagem "ACESSO PERMITIDO".

O ESP32 receberá o comando e acionará a fechadura por 2 segundos.

❓ Solução de Problemas
Erro Num GPUs Available: 0:

Verifique se o CUDA 11.2 e cuDNN 8.1 estão instalados corretamente.

Verifique se as Variáveis de Ambiente do Windows (PATH, CUDA_PATH) incluem os caminhos para a pasta bin e lib do CUDA.

Lag no Vídeo:

Certifique-se de que o script está rodando com a GPU.

Se estiver usando CPU, ajuste a variável PROCESSAR_A_CADA_N_FRAMES no código para 5 ou mais.

Timeout na conexão com ESP32:

Verifique se o PC e o ESP32 estão na mesma rede Wi-Fi (frequência 2.4GHz).

Se usar hotspot de celular, desative a opção "Isolamento de AP" nas configurações do Android/iOS.

🛠 Tecnologias Utilizadas
Python - Linguagem Principal

Flask - Framework Web

DeepFace - Framework de Reconhecimento Facial

TensorFlow - Backend de Machine Learning

OpenCV - Manipulação de Imagem e Vídeo

Arduino IDE - Programação do Microcontrolador

<div align="center"> <sub>Desenvolvido por Lucas Viana da Silva</sub> </div>
