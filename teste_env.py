from base64 import b64decode

with open(".env", encoding="utf-8-sig") as f:
    for n, linha in enumerate(f, 1):
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        nome, valor = linha.split("=", 1)
        valor = valor.strip().strip('"').strip("'")
        extra = ""
        if "." in valor:
            p = valor.split(".")[0]
            p += "=" * (-len(p) % 4)
            try:
                extra = " -> ID " + b64decode(p).decode()
            except Exception:
                pass
        print(f"linha {n}: {nome} ({len(valor)} caracteres){extra}")