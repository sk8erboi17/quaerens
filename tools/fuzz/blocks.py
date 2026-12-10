"""Scrive i blocchi di dati di quaerens/tests/all.tex come file separati.

Uso: python3 -I blocks.py <cartella> [<nome>...]

I dati dei test stanno tutti in quaerens/tests/all.tex, divisi in blocchi dalle righe
"% FILE: <nome>". Gli script che vogliono dei file .tex di dati (i modi check
di fuzz_derivatives.py, fuzz_multivariable.py e latex_oracle.py, compare.py,
fuzz_crash.py) e il programma stesso li leggono da file: questo script scrive
nella <cartella> un file per blocco, <nome>.tex, o <nome>.cert per un
certificato (un blocco che comincia con "certificate"). Senza nomi scrive
tutti i blocchi; con dei nomi, solo quelli, e un nome può essere anche il
percorso che il blocco aveva quando era un file
(tests/integrals/book_integrals.tex). La <cartella> va scelta fuori dal
repository.
"""
import os
import re
import sys


def blocks(text):
    """I blocchi di text, come coppie (nome, contenuto), nell'ordine del file. Il
    contenuto va dalla riga dopo "% FILE: <nome>" alla riga "% FILE: " successiva,
    esclusa, come lo legge read_domain_file() in quaerens/tests/all_tests.c."""
    found = []
    for match in re.finditer(r"\n% FILE: ([^\n]+)\n", text):
        start = match.end()
        end = text.find("\n% FILE: ", start)
        found.append((match.group(1), text[start:end if end >= 0 else len(text)]))
    return found


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    folder, names = sys.argv[1], [os.path.splitext(os.path.basename(n))[0] for n in sys.argv[2:]]
    repository = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    text = open(os.path.join(repository, "quaerens", "tests", "all.tex"), encoding="utf-8").read()
    every = dict(blocks(text))
    missing = [n for n in names if n not in every]
    if missing:
        print("no block of quaerens/tests/all.tex named " + ", ".join(missing))
        return 1
    os.makedirs(folder, exist_ok=True)
    for name in names or every:
        content = every[name]
        extension = ".cert" if content.startswith("certificate") else ".tex"
        with open(os.path.join(folder, name + extension), "w", encoding="utf-8") as out:
            out.write(content)
    print("%d blocks written in %s" % (len(names or every), folder))
    return 0


if __name__ == "__main__":
    sys.exit(main())
