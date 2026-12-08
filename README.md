# Transcritor de Áudio

Transforma qualquer arquivo de áudio ou vídeo em texto, **rodando no seu próprio computador**. Depois de instalado, funciona sem internet e nada é enviado para fora.

Usa o [faster-whisper](https://github.com/SYSTRAN/faster-whisper), uma versão otimizada do Whisper da OpenAI.

Formatos aceitos: mp3, wav, m4a, ogg, opus (áudios do WhatsApp), flac, aac, wma, amr, mp4, mkv, webm, mov, avi e outros.

---

## 1. Instalação (uma vez só)

**Pré-requisito:** Python 3.9 ou mais novo ([python.org/downloads](https://www.python.org/downloads/)).
No Windows, marque a caixa **"Add python.exe to PATH"** na primeira tela do instalador do Python.

| Sistema | O que fazer |
|---|---|
| **Windows** | Dê dois cliques em `instalar.bat` |
| **macOS / Linux** | No terminal, dentro desta pasta: `bash instalar.sh` |

> Na **primeira transcrição** o programa baixa o modelo de voz (de ~75 MB a ~3 GB, conforme o tamanho escolhido). Depois ele fica salvo e não precisa mais de internet.

---

## 2. Como usar

### Jeito mais fácil (Windows)
**Arraste** um arquivo de áudio, vários arquivos ou uma pasta inteira **para cima do `transcrever.bat`**.
O texto aparece na tela enquanto é transcrito, e um `.txt` com o mesmo nome do áudio é salvo ao lado dele.

### Pelo terminal

```bash
# Windows
transcrever.bat reuniao.m4a

# macOS / Linux
./transcrever.sh reuniao.m4a
```

### Exemplos úteis

```bash
# Texto + legenda .srt
transcrever.bat video.mp4 --formatos txt,srt

# Texto com marcação de tempo em cada frase
transcrever.bat entrevista.mp3 --formatos tempo

# Transcrever uma pasta inteira (com subpastas), salvando em outra pasta
transcrever.bat "C:\Audios" --recursivo --saida "C:\Transcricoes"

# Mais precisão (mais lento)
transcrever.bat palestra.mp3 --modelo medium

# Áudio em inglês, ou detectar o idioma sozinho
transcrever.bat podcast.mp3 --idioma en
transcrever.bat podcast.mp3 --idioma auto

# Ajudar o modelo a acertar nomes e termos técnicos
transcrever.bat aula.mp3 --contexto "Professora Joana Matos, Kubernetes, PostgreSQL"

# Separar as falas por pessoa (Locutor 1, Locutor 2...)
transcrever.bat reuniao.mp3 --locutores
transcrever.bat entrevista.mp3 --num-locutores 2
```

---

## 3. Opções

| Opção | O que faz | Padrão |
|---|---|---|
| `-m`, `--modelo` | `tiny`, `base`, `small`, `medium`, `turbo`, `large-v3` | `small` |
| `-i`, `--idioma` | `pt`, `en`, `es`... ou `auto` | `pt` |
| `-f`, `--formatos` | `txt`, `tempo`, `srt`, `vtt` (pode combinar com vírgula) | `txt` |
| `-s`, `--saida` | Pasta onde salvar os resultados | mesma pasta do áudio |
| `-d`, `--dispositivo` | `cpu` ou `cuda` (placa de vídeo NVIDIA) | `cpu` |
| `-r`, `--recursivo` | Inclui subpastas | desligado |
| `--sobrescrever` | Refaz arquivos que já têm transcrição | desligado |
| `--contexto "..."` | Nomes e termos para melhorar a grafia | — |
| `--traduzir` | Traduz a fala para inglês | desligado |
| `-l`, `--locutores` | Separa as falas por pessoa ([veja abaixo](#separando-as-falas-por-pessoa)) | desligado |
| `-n`, `--num-locutores` | Quantas pessoas falam, se você souber (já ativa `--locutores`) | automático |
| `--sem-vad` | Não pula os trechos de silêncio | desligado |
| `-q`, `--silencioso` | Mostra só a porcentagem, sem o texto | desligado |

### Formatos de saída

- **txt**: texto corrido, com parágrafos nas pausas longas
- **tempo**: `arquivo_com_tempo.txt`, uma frase por linha com `[mm:ss]`
- **srt** / **vtt**: legendas para vídeo (YouTube, VLC, Premiere etc.)

### Separando as falas por pessoa

Com `--locutores`, cada trecho recebe a identificação de quem está falando:

```
[01:12] Locutor 1: Então, sobre o prazo...
[01:18] Locutor 2: Acho que dá para entregar sexta.
```

- O programa não sabe o **nome** das pessoas, só que as vozes são diferentes. Depois é só trocar "Locutor 1" pelo nome com o "localizar e substituir" do editor.
- Se você sabe quantas pessoas falam, use `--num-locutores` (por exemplo, `-n 2`). Sem isso, o programa adivinha o número e às vezes divide a mesma pessoa em duas, ou junta duas pessoas parecidas.
- Funciona melhor com cada pessoa falando na sua vez. Falas sobrepostas, vozes muito parecidas e áudio com muito ruído causam mais erros.
- Na primeira vez são baixados ~32 MB de modelos para a pasta `modelos_locutores`.

---

## 4. Qual modelo escolher?

| Modelo | Tamanho | Velocidade em CPU* | Qualidade |
|---|---|---|---|
| `tiny` | 75 MB | muito rápido | básica, erra bastante |
| `base` | 145 MB | rápido | razoável |
| **`small`** | 480 MB | **bom equilíbrio** | **boa para português** |
| `medium` | 1,5 GB | lento | muito boa |
| `turbo` | 1,6 GB | lento em CPU, rápido em GPU | excelente |
| `large-v3` | 3 GB | muito lento em CPU | a melhor |

\* Como referência, em um notebook comum o `small` leva aproximadamente de um terço até o tempo total do áudio. Com placa NVIDIA (`--dispositivo cuda`) tudo fica de 5 a 10 vezes mais rápido.

---

## 5. Usando a placa de vídeo NVIDIA (opcional)

Se você tem uma GPU NVIDIA, pode acelerar bastante:

```bash
.venv\Scripts\python -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"     # Windows
.venv/bin/python -m pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"         # Linux
```

Depois use `--dispositivo cuda`. Se a GPU não funcionar, o programa avisa e continua no processador.
(Detalhes na [documentação do faster-whisper](https://github.com/SYSTRAN/faster-whisper#gpu).) No Mac não há suporte a GPU, mas a CPU dos Macs M1/M2/M3 já é rápida.

---

## 6. Problemas comuns

- **"Python não encontrado"**: reinstale o Python marcando "Add to PATH".
- **Primeira execução demorando**: o modelo está sendo baixado. Isso só acontece uma vez.
- **Texto com erros de nomes próprios**: use `--contexto` com os nomes certos, ou um modelo maior.
- **Repetições estranhas no texto**: normalmente aparecem em trechos com música ou ruído. Tente `--modelo medium`.
- **Muito lento**: use `--modelo base`, ou a GPU se tiver.
- **Pessoas trocadas ou "locutores" a mais**: informe o número de pessoas com `--num-locutores`.
