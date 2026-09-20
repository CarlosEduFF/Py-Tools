"""
TruthRecognize — analisador de estresse vocal (best-effort).

IMPORTANTE: isto NÃO é um detector de mentira confiável. Não existe método
de voz ou de texto que comprove veracidade com precisão alta — nem
pesquisas acadêmicas sérias conseguem isso. O que este script faz é medir
sinais associados a estresse/tensão vocal (pitch, jitter, taxa de fala,
pausas), que a literatura relaciona *fracamente* a nervosismo — não a
mentira em si. Trate a saída como curiosidade, não como prova de nada.
"""

import io
import wave

import librosa
import numpy as np
import speech_recognition as sr

TAXA_FALA_REFERENCIA = 3.0  # sílabas/segundo aproximadas de fala calma (heurística)


def ouvir_microfone():
    reconhecedor = sr.Recognizer()

    with sr.Microphone() as fonte:
        reconhecedor.adjust_for_ambient_noise(fonte)
        print("Fale agora...")
        audio = reconhecedor.listen(fonte)

    texto = None
    try:
        texto = reconhecedor.recognize_google(audio, language="pt-BR")
        print(f"Você disse: {texto}")
    except sr.UnknownValueError:
        print("Não consegui entender o áudio (seguindo apenas com análise vocal).")
    except sr.RequestError as e:
        print(f"Erro ao se comunicar com o serviço de reconhecimento: {e}")

    return audio, texto


def audio_para_array(audio):
    """Converte o AudioData do SpeechRecognition em array numpy float32 + sample rate."""
    wav_bytes = audio.get_wav_data()
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        sr_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    amostras = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return amostras, sr_rate


def extrair_features_prosodicas(amostras, taxa_amostragem):
    """Extrai sinais associados (fracamente) a tensão/estresse vocal."""
    duracao = len(amostras) / taxa_amostragem

    # Pitch (F0) via pyin — mais robusto que autocorrelação simples
    f0, vozeado, _ = librosa.pyin(
        amostras,
        fmin=librosa.note_to_hz("C2"),
        fmax=librosa.note_to_hz("C7"),
        sr=taxa_amostragem,
    )
    f0_valido = f0[~np.isnan(f0)] if f0 is not None else np.array([])

    pitch_media = float(np.mean(f0_valido)) if f0_valido.size else 0.0
    pitch_desvio = float(np.std(f0_valido)) if f0_valido.size else 0.0

    # Jitter aproximado: variação ciclo-a-ciclo do pitch (proxy simples, não é o jitter clínico)
    if f0_valido.size > 1:
        diffs = np.abs(np.diff(f0_valido))
        jitter = float(np.mean(diffs) / pitch_media) if pitch_media > 0 else 0.0
    else:
        jitter = 0.0

    # Energia RMS (intensidade) e sua variação
    rms = librosa.feature.rms(y=amostras)[0]
    energia_media = float(np.mean(rms))
    energia_desvio = float(np.std(rms))

    # Proporção de silêncio/pausas: quadros com energia abaixo de um limiar
    limiar_silencio = energia_media * 0.3
    proporcao_pausas = float(np.mean(rms < limiar_silencio)) if rms.size else 0.0

    return {
        "duracao_s": duracao,
        "pitch_media_hz": pitch_media,
        "pitch_desvio_hz": pitch_desvio,
        "jitter_aprox": jitter,
        "energia_media": energia_media,
        "energia_desvio": energia_desvio,
        "proporcao_pausas": proporcao_pausas,
    }


def calcular_indice_estresse(features):
    """
    Heurística simples e transparente (0 a 1) combinando os sinais extraídos.
    Pesos arbitrários — não calibrados em dados reais. Ajuste conforme necessário.
    """
    sinais = []

    # Pitch muito variável costuma ser associado a tensão/ansiedade
    if features["pitch_media_hz"] > 0:
        variabilidade_pitch = features["pitch_desvio_hz"] / features["pitch_media_hz"]
        sinais.append(min(variabilidade_pitch / 0.3, 1.0))  # normaliza contra ~30% de variação

    # Jitter alto → instabilidade vocal
    sinais.append(min(features["jitter_aprox"] / 0.05, 1.0))

    # Muita pausa/hesitação
    sinais.append(min(features["proporcao_pausas"] / 0.5, 1.0))

    # Energia muito instável
    if features["energia_media"] > 0:
        variabilidade_energia = features["energia_desvio"] / features["energia_media"]
        sinais.append(min(variabilidade_energia / 1.0, 1.0))

    if not sinais:
        return 0.0

    return float(np.clip(np.mean(sinais), 0.0, 1.0))


def interpretar_indice(indice):
    if indice < 0.3:
        return "Voz estável — poucos sinais de tensão."
    elif indice < 0.6:
        return "Alguns sinais de tensão vocal — nada conclusivo."
    else:
        return "Vários sinais de tensão vocal (pitch instável, hesitação, energia irregular)."


if __name__ == "__main__":
    audio, texto = ouvir_microfone()

    amostras, taxa = audio_para_array(audio)
    features = extrair_features_prosodicas(amostras, taxa)
    indice = calcular_indice_estresse(features)

    print("\n--- Análise vocal (best-effort, não é prova de mentira) ---")
    for chave, valor in features.items():
        print(f"{chave}: {valor:.3f}")

    print(f"\nÍndice de estresse vocal: {indice:.2f}")
    print(interpretar_indice(indice))
    print(
        "\nLembrete: isto mede tensão/estresse vocal aproximado, não veracidade. "
        "Nervosismo não é sinônimo de mentira, e calma não é sinônimo de verdade."
    )
