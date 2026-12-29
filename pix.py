"""Monta o Pix copia e cola estático (padrão BR Code do Banco Central)."""
import unicodedata


def campo(codigo, valor):
    return f"{codigo}{len(valor):02d}{valor}"


def limpar(texto, limite):
    sem_acento = unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode()
    return "".join(c for c in sem_acento if c.isalnum() or c == " ")[:limite]


def crc16(texto):
    crc = 0xFFFF
    for byte in texto.encode():
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return f"{crc:04X}"


def gerar_pix(chave, valor, nome, cidade):
    base = (
        campo("00", "01")
        + campo("26", campo("00", "br.gov.bcb.pix") + campo("01", chave))
        + campo("52", "0000") + campo("53", "986") + campo("54", f"{valor:.2f}")
        + campo("58", "BR") + campo("59", limpar(nome, 25)) + campo("60", limpar(cidade, 15))
        + campo("62", campo("05", "***")) + "6304"
    )
    return base + crc16(base)
