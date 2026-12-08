#!/usr/bin/env python3
"""
Transcritor de áudio para texto, rodando 100% no seu computador.

Usa o faster-whisper (versão otimizada do Whisper da OpenAI). Aceita
praticamente qualquer formato de áudio ou vídeo (mp3, wav, m4a, ogg,
opus, flac, aac, wma, mp4, mkv, webm, mov...), sem precisar instalar
o ffmpeg separadamente.

Exemplos:
    python transcrever.py audio.mp3
    python transcrever.py reuniao.m4a --formatos txt,srt
    python transcrever.py pasta_de_audios --modelo medium --idioma pt
    python transcrever.py video.mp4 --saida transcricoes --dispositivo cuda
    python transcrever.py entrevista.mp3 --locutores --num-locutores 2
"""

import argparse
import sys
import time
from pathlib import Path

# Garante acentos corretos no terminal do Windows
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

EXTENSOES = {
    ".mp3", ".wav", ".m4a", ".ogg", ".oga", ".opus", ".flac", ".aac",
    ".wma", ".amr", ".aiff", ".aif", ".3gp", ".mp4", ".mkv", ".webm",
    ".mov", ".avi", ".m4v", ".mpeg", ".mpg",
}

MODELOS = ["tiny", "base", "small", "medium", "large-v3", "turbo"]
FORMATOS = {"txt", "srt", "vtt", "tempo"}

# Modelos para separar locutores (sherpa-onnx), baixados no primeiro uso
PASTA_MODELOS_LOCUTORES = Path(__file__).resolve().parent / "modelos_locutores"
_URL_SHERPA = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
URL_SEGMENTACAO = (f"{_URL_SHERPA}/speaker-segmentation-models/"
                   "sherpa-onnx-pyannote-segmentation-3-0.tar.bz2")
URL_VOZES = (f"{_URL_SHERPA}/speaker-recongition-models/"
             "wespeaker_en_voxceleb_resnet34_LM.onnx")


# ---------------------------------------------------------------------------
# Utilitários
# ---------------------------------------------------------------------------

def tempo_srt(segundos: float, sep: str = ",") -> str:
    ms = int(round(segundos * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def tempo_curto(segundos: float) -> str:
    s = int(segundos)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def coletar_arquivos(entradas, recursivo: bool):
    arquivos = []
    for entrada in entradas:
        p = Path(entrada).expanduser()
        if p.is_dir():
            padrao = "**/*" if recursivo else "*"
            achados = sorted(
                f for f in p.glob(padrao)
                if f.is_file() and f.suffix.lower() in EXTENSOES
            )
            if not achados:
                print(f"[aviso] Nenhum arquivo de áudio/vídeo em: {p}")
            arquivos.extend(achados)
        elif p.is_file():
            arquivos.append(p)
        else:
            print(f"[aviso] Não encontrado: {p}")
    # remove duplicados mantendo a ordem
    vistos, unicos = set(), []
    for a in arquivos:
        chave = a.resolve()
        if chave not in vistos:
            vistos.add(chave)
            unicos.append(a)
    return unicos


def caminhos_saida(destino_base: Path, formatos):
    mapa = {
        "txt": destino_base.with_suffix(".txt"),
        "tempo": destino_base.with_name(destino_base.name + "_com_tempo.txt"),
        "srt": destino_base.with_suffix(".srt"),
        "vtt": destino_base.with_suffix(".vtt"),
    }
    return [mapa[f] for f in sorted(formatos)]


def com_locutor(s) -> str:
    """Texto do segmento com o rótulo do locutor na frente, se houver."""
    if s.get("locutor"):
        return f"Locutor {s['locutor']}: {s['texto']}"
    return s["texto"]


def salvar(segmentos, destino_base: Path, formatos):
    gerados = []
    if "txt" in formatos:
        caminho = destino_base.with_suffix(".txt")
        texto = " ".join(s["texto"] for s in segmentos).strip()
        partes, atual, anterior = [], [], None
        for s in segmentos:
            # novo parágrafo a cada troca de locutor ou, sem locutores,
            # nas pausas longas (> 2 s) para facilitar a leitura
            if atual and anterior is not None and (
                    s.get("locutor") != anterior.get("locutor")
                    or (not s.get("locutor") and s["inicio"] - anterior["fim"] > 2.0)):
                partes.append(atual)
                atual = []
            atual.append(s)
            anterior = s
        if atual:
            partes.append(atual)
        if partes:
            texto = "\n\n".join(
                com_locutor({"locutor": p[0].get("locutor"),
                             "texto": " ".join(s["texto"] for s in p)})
                for p in partes)
        caminho.write_text(texto + "\n", encoding="utf-8")
        gerados.append(caminho)

    if "tempo" in formatos:
        caminho = destino_base.with_name(destino_base.name + "_com_tempo.txt")
        linhas = [f"[{tempo_curto(s['inicio'])}] {com_locutor(s)}" for s in segmentos]
        caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")
        gerados.append(caminho)

    if "srt" in formatos:
        caminho = destino_base.with_suffix(".srt")
        blocos = [
            f"{i}\n{tempo_srt(s['inicio'])} --> {tempo_srt(s['fim'])}\n{com_locutor(s)}\n"
            for i, s in enumerate(segmentos, 1)
        ]
        caminho.write_text("\n".join(blocos), encoding="utf-8")
        gerados.append(caminho)

    if "vtt" in formatos:
        caminho = destino_base.with_suffix(".vtt")
        blocos = ["WEBVTT\n"] + [
            f"{tempo_srt(s['inicio'], '.')} --> {tempo_srt(s['fim'], '.')}\n{com_locutor(s)}\n"
            for s in segmentos
        ]
        caminho.write_text("\n".join(blocos), encoding="utf-8")
        gerados.append(caminho)

    return gerados


# ---------------------------------------------------------------------------
# Modelo
# ---------------------------------------------------------------------------

def preparar_bibliotecas_cuda():
    """Torna visíveis as bibliotecas CUDA instaladas via pip (nvidia-cublas-cu12,
    nvidia-cudnn-cu12). Sem isso o sistema não as encontra dentro do .venv."""
    try:
        import nvidia
    except ImportError:
        return
    for base in getattr(nvidia, "__path__", []):
        base = Path(base)
        if sys.platform == "win32":
            import os
            for pasta in base.glob("*/bin"):
                os.add_dll_directory(str(pasta))
        else:
            import ctypes
            for padrao in ("libcublas*.so*", "libcudnn*.so*"):
                for lib in sorted(base.glob(f"*/lib/{padrao}")):
                    try:
                        ctypes.CDLL(str(lib), mode=ctypes.RTLD_GLOBAL)
                    except OSError:
                        pass


def carregar_modelo(nome: str, dispositivo: str):
    if dispositivo == "cuda":
        preparar_bibliotecas_cuda()

    import numpy as np
    from faster_whisper import WhisperModel

    if dispositivo == "cuda":
        try:
            print(f"Carregando modelo '{nome}' na GPU (CUDA)...")
            modelo = WhisperModel(nome, device="cuda", compute_type="float16")
            # As bibliotecas CUDA só são carregadas no primeiro uso; testa já
            # aqui para poder cair para a CPU em vez de falhar no meio.
            list(modelo.transcribe(np.zeros(16000, dtype=np.float32))[0])
            return modelo, "cuda"
        except Exception as e:
            print(f"[aviso] Não deu para usar a GPU ({e}). Usando o processador.")
    print(f"Carregando modelo '{nome}' no processador (CPU)...")
    print("(Na primeira vez o modelo é baixado da internet; depois fica salvo.)")
    return WhisperModel(nome, device="cpu", compute_type="int8"), "cpu"


# ---------------------------------------------------------------------------
# Separação de locutores (sherpa-onnx)
# ---------------------------------------------------------------------------

def _baixar(url: str, destino: Path):
    import urllib.request
    print(f"  Baixando {destino.name}...")
    temporario = destino.with_name(destino.name + ".parcial")
    urllib.request.urlretrieve(url, temporario)
    temporario.replace(destino)


def baixar_modelos_locutores():
    """Baixa (só na primeira vez) os modelos de segmentação e de vozes."""
    import tarfile
    pasta = PASTA_MODELOS_LOCUTORES
    pasta.mkdir(parents=True, exist_ok=True)
    segmentacao = pasta / "segmentacao.onnx"
    vozes = pasta / "vozes.onnx"

    if not segmentacao.exists():
        pacote = pasta / "segmentacao.tar.bz2"
        _baixar(URL_SEGMENTACAO, pacote)
        with tarfile.open(pacote) as tar:
            membro = next(m for m in tar.getmembers()
                          if m.isfile() and m.name.endswith("/model.onnx"))
            temporario = segmentacao.with_name("segmentacao.onnx.parcial")
            temporario.write_bytes(tar.extractfile(membro).read())
            temporario.replace(segmentacao)
        pacote.unlink()
    if not vozes.exists():
        _baixar(URL_VOZES, vozes)
    return segmentacao, vozes


def carregar_separador(num_locutores):
    import sherpa_onnx

    print("Carregando o separador de locutores...")
    segmentacao, vozes = baixar_modelos_locutores()
    config = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(
                model=str(segmentacao)),
        ),
        embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(vozes)),
        clustering=sherpa_onnx.FastClusteringConfig(
            num_clusters=num_locutores or -1, threshold=0.5),
        min_duration_on=0.3,
        min_duration_off=0.5,
    )
    if not config.validate():
        raise RuntimeError("configuração inválida do separador de locutores")
    return sherpa_onnx.OfflineSpeakerDiarization(config)


def identificar_locutores(separador, audio):
    """Devolve a lista de falas (inicio, fim, locutor), com os locutores
    numerados a partir de 1 na ordem em que aparecem."""
    ultimo = [-1]

    def progresso(feitos, total):
        pct = int(100 * feitos / max(total, 1))
        if pct != ultimo[0]:
            ultimo[0] = pct
            print(f"\r  Identificando locutores: {pct:3d}%", end="", flush=True)
        return 0

    resultado = separador.process(audio, callback=progresso).sort_by_start_time()
    print()
    numeros, falas = {}, []
    for r in resultado:
        numero = numeros.setdefault(r.speaker, len(numeros) + 1)
        falas.append((r.start, r.end, numero))
    return falas


def _locutor_em(falas, inicios, maior_fala, ini, fim):
    """Locutor que mais fala no intervalo [ini, fim] (ou o mais próximo)."""
    import bisect
    hi = bisect.bisect_right(inicios, fim)
    tempo = {}
    j = hi - 1
    while j >= 0 and inicios[j] >= ini - maior_fala:
        f_ini, f_fim, loc = falas[j]
        sobreposicao = min(fim, f_fim) - max(ini, f_ini)
        if sobreposicao > 0:
            tempo[loc] = tempo.get(loc, 0) + sobreposicao
        j -= 1
    if tempo:
        return max(tempo, key=tempo.get)
    meio = (ini + fim) / 2
    vizinhas = [falas[k] for k in (hi - 1, hi) if 0 <= k < len(falas)]
    if not vizinhas:
        return None
    return min(vizinhas,
               key=lambda f: min(abs(meio - f[0]), abs(meio - f[1])))[2]


def atribuir_locutores(segmentos, falas):
    """Atribui um locutor a cada palavra e divide os segmentos onde a
    pessoa que fala muda."""
    if not falas:
        return segmentos
    inicios = [f[0] for f in falas]
    maior_fala = max(f[1] - f[0] for f in falas)
    resultado = []
    for seg in segmentos:
        palavras = seg.get("palavras") or []
        if not palavras:
            loc = _locutor_em(falas, inicios, maior_fala, seg["inicio"], seg["fim"])
            resultado.append({**seg, "locutor": loc})
            continue
        trechos = []
        for p in palavras:
            # o Whisper às vezes estica o início da palavra sobre a pausa
            # anterior; considera no máximo o último 1 s dela
            loc = _locutor_em(falas, inicios, maior_fala,
                              max(p.start, p.end - 1.0), p.end)
            if trechos and trechos[-1]["locutor"] == loc:
                trechos[-1]["fim"] = p.end
                trechos[-1]["texto"] += p.word
                trechos[-1]["n"] += 1
            else:
                trechos.append({"inicio": p.start, "fim": p.end,
                                "texto": p.word, "locutor": loc, "n": 1})
        # um pedaço de uma palavra só dentro de uma frase quase sempre é
        # erro de fronteira: junta ao vizinho
        i = 0
        while len(trechos) > 1 and i < len(trechos):
            if trechos[i]["n"] == 1:
                t = trechos.pop(i)
                if i > 0:
                    trechos[i - 1]["texto"] += t["texto"]
                    trechos[i - 1]["fim"] = t["fim"]
                    trechos[i - 1]["n"] += 1
                else:
                    trechos[0]["texto"] = t["texto"] + trechos[0]["texto"]
                    trechos[0]["inicio"] = t["inicio"]
                    trechos[0]["n"] += 1
                # vizinhos do mesmo locutor que ficaram lado a lado se unem
                j = max(i - 1, 0)
                if (j + 1 < len(trechos)
                        and trechos[j]["locutor"] == trechos[j + 1]["locutor"]):
                    prox = trechos.pop(j + 1)
                    trechos[j]["texto"] += prox["texto"]
                    trechos[j]["fim"] = prox["fim"]
                    trechos[j]["n"] += prox["n"]
                i = 0
                continue
            i += 1
        for t in trechos:
            t.pop("n")
            t["texto"] = t["texto"].strip()
        resultado.extend(t for t in trechos if t["texto"])
    for s in resultado:
        s.pop("palavras", None)
    return resultado


def transcrever_arquivo(modelo, arquivo: Path, args, separador=None):
    entrada = str(arquivo)
    if separador is not None:
        from faster_whisper import decode_audio
        entrada = decode_audio(entrada, sampling_rate=separador.sample_rate)

    segmentos_iter, info = modelo.transcribe(
        entrada,
        language=None if args.idioma == "auto" else args.idioma,
        task="translate" if args.traduzir else "transcribe",
        beam_size=5,
        vad_filter=not args.sem_vad,
        initial_prompt=args.contexto,
        word_timestamps=separador is not None,
    )

    duracao = info.duration or 0
    if args.idioma == "auto":
        print(f"  Idioma detectado: {info.language} ({info.language_probability:.0%})")
    print(f"  Duração: {tempo_curto(duracao)}")

    segmentos = []
    for seg in segmentos_iter:
        texto = seg.text.strip()
        if not texto:
            continue
        segmentos.append({"inicio": seg.start, "fim": seg.end, "texto": texto,
                          "palavras": seg.words})
        if args.silencioso:
            if duracao:
                pct = min(seg.end / duracao, 1.0)
                print(f"\r  Progresso: {pct:6.1%}", end="", flush=True)
        else:
            pct = f"{min(seg.end / duracao, 1.0):5.1%} " if duracao else ""
            print(f"  {pct}[{tempo_curto(seg.start)}] {texto}")
    if args.silencioso:
        print()

    if separador is not None and segmentos:
        falas = identificar_locutores(separador, entrada)
        segmentos = atribuir_locutores(segmentos, falas)
        qtd = len({s["locutor"] for s in segmentos if s.get("locutor")})
        print(f"  Locutores identificados: {qtd}")
    for s in segmentos:
        s.pop("palavras", None)
    return segmentos


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Transcreve arquivos de áudio ou vídeo para texto (offline).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Modelos (do mais rápido ao mais preciso):\n"
            "  tiny < base < small < medium < turbo < large-v3\n"
            "  'small' é um bom equilíbrio em CPU; 'turbo' é ótimo se tiver GPU.\n"
        ),
    )
    parser.add_argument("entradas", nargs="+",
                        help="Arquivos de áudio/vídeo ou pastas.")
    parser.add_argument("-m", "--modelo", default="small", choices=MODELOS,
                        help="Tamanho do modelo (padrão: small).")
    parser.add_argument("-i", "--idioma", default="pt",
                        help="Código do idioma (pt, en, es...) ou 'auto' (padrão: pt).")
    parser.add_argument("-f", "--formatos", default="txt",
                        help="Formatos de saída separados por vírgula: "
                             "txt, tempo, srt, vtt (padrão: txt).")
    parser.add_argument("-s", "--saida",
                        help="Pasta onde salvar (padrão: a mesma pasta do áudio).")
    parser.add_argument("-d", "--dispositivo", default="cpu", choices=["cpu", "cuda"],
                        help="cpu (padrão) ou cuda para placa NVIDIA.")
    parser.add_argument("-r", "--recursivo", action="store_true",
                        help="Ao receber uma pasta, incluir subpastas.")
    parser.add_argument("--sobrescrever", action="store_true",
                        help="Refazer mesmo se a transcrição já existir.")
    parser.add_argument("--traduzir", action="store_true",
                        help="Traduzir a fala para inglês em vez de transcrever.")
    parser.add_argument("--contexto",
                        help="Texto de contexto (nomes, termos técnicos) "
                             "para ajudar o modelo a acertar a grafia.")
    parser.add_argument("-l", "--locutores", action="store_true",
                        help="Separa as falas por locutor (Locutor 1, Locutor 2...).")
    parser.add_argument("-n", "--num-locutores", type=int, metavar="N",
                        help="Quantas pessoas falam no áudio, se você souber "
                             "(melhora a separação; já ativa --locutores).")
    parser.add_argument("--sem-vad", action="store_true",
                        help="Desliga o filtro que pula trechos de silêncio.")
    parser.add_argument("-q", "--silencioso", action="store_true",
                        help="Mostra só o progresso, sem o texto na tela.")
    args = parser.parse_args()

    formatos = {f.strip().lower() for f in args.formatos.split(",") if f.strip()}
    invalidos = formatos - FORMATOS
    if invalidos or not formatos:
        parser.error(f"Formato inválido: {', '.join(invalidos) or '(vazio)'}. "
                     f"Use: {', '.join(sorted(FORMATOS))}")

    if args.num_locutores is not None:
        if args.num_locutores < 1:
            parser.error("--num-locutores precisa ser 1 ou mais.")
        args.locutores = True

    arquivos = coletar_arquivos(args.entradas, args.recursivo)
    if not arquivos:
        print("Nenhum arquivo para transcrever.")
        return 1

    pasta_saida = Path(args.saida).expanduser() if args.saida else None
    if pasta_saida:
        pasta_saida.mkdir(parents=True, exist_ok=True)

    try:
        modelo, _ = carregar_modelo(args.modelo, args.dispositivo)
    except ImportError:
        print("O pacote 'faster-whisper' não está instalado. "
              "Rode o instalador (instalar.bat ou instalar.sh) primeiro.")
        return 1

    separador = None
    if args.locutores:
        try:
            separador = carregar_separador(args.num_locutores)
        except ImportError:
            print("O pacote 'sherpa-onnx' não está instalado. Rode o instalador "
                  "(instalar.bat ou instalar.sh) de novo para atualizar.")
            return 1
        except Exception as e:
            print(f"[erro] Não deu para preparar a separação de locutores: {e}")
            return 1

    ok, falhas = 0, []
    for n, arquivo in enumerate(arquivos, 1):
        destino_base = (pasta_saida or arquivo.parent) / arquivo.stem
        if not args.sobrescrever and all(
                c.exists() for c in caminhos_saida(destino_base, formatos)):
            print(f"\n[{n}/{len(arquivos)}] {arquivo.name} — já transcrito, pulando "
                  f"(use --sobrescrever para refazer).")
            continue

        print(f"\n[{n}/{len(arquivos)}] {arquivo.name}")
        inicio = time.time()
        try:
            segmentos = transcrever_arquivo(modelo, arquivo, args, separador)
        except KeyboardInterrupt:
            print("\nInterrompido pelo usuário.")
            return 130
        except Exception as e:
            print(f"  [erro] Falha ao transcrever: {e}")
            falhas.append(arquivo.name)
            continue

        if not segmentos:
            print("  [aviso] Nenhuma fala reconhecida neste arquivo.")
        gerados = salvar(segmentos, destino_base, formatos)
        print(f"  Pronto em {tempo_curto(time.time() - inicio)}. Salvo em:")
        for g in gerados:
            print(f"    {g}")
        ok += 1

    print(f"\nConcluído: {ok} arquivo(s) transcrito(s).")
    if falhas:
        print(f"Falharam: {', '.join(falhas)}")
    return 0 if not falhas else 2


if __name__ == "__main__":
    sys.exit(main())
