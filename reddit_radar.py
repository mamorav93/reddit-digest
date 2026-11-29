"""Radar de Reddit (IA / Claude) — lee por la API oficial lo más votado desde la última pasada.

Credenciales: variables de usuario de Windows REDDIT_CLIENT_ID y REDDIT_CLIENT_SECRET
(app de tipo «script» creada por Miguel en https://www.reddit.com/prefs/apps). Nunca se imprimen.
Solo lectura de contenido público (OAuth «client_credentials», sin usuario).

Uso:  py -X utf8 "F:\\Miguel\\Claude\\Proyectos\\Radar-Reddit\\reddit_radar.py" [--dias N] [--post URL]
Salida: datos\\AAAA-MM-DD.json y datos\\AAAA-MM-DD.md (crudo para que Claude lo resuma).
"""
import base64, json, os, sys, time, urllib.parse, urllib.request, winreg
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DATOS = AQUI / "datos"; DATOS.mkdir(exist_ok=True)
ESTADO = AQUI / "estado.json"
SUBS = ["ClaudeAI", "ClaudeCode", "LocalLLaMA"]
POR_SUB, COMENTARIOS, MIN_SCORE = 15, 6, 20
UA = "windows:radar-reddit-personal:v1.0"


def var_usuario(nombre):
    v = os.environ.get(nombre)
    if v: return v
    try:  # las variables recién creadas no llegan a procesos ya abiertos: se leen del registro
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            return winreg.QueryValueEx(k, nombre)[0]
    except OSError:
        return None


def token():
    cid, sec = var_usuario("REDDIT_CLIENT_ID"), var_usuario("REDDIT_CLIENT_SECRET")
    if not cid or not sec:
        sys.exit("FALTAN CREDENCIALES: no existen REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET en las variables de usuario.")
    req = urllib.request.Request("https://www.reddit.com/api/v1/access_token",
                                 data=b"grant_type=client_credentials",
                                 headers={"User-Agent": UA,
                                          "Authorization": "Basic " + base64.b64encode(f"{cid}:{sec}".encode()).decode()})
    try:
        return json.load(urllib.request.urlopen(req, timeout=20))["access_token"]
    except Exception as e:
        sys.exit(f"ERROR DE AUTENTICACION con Reddit ({type(e).__name__}: {getattr(e, 'code', '')}). Revisa la app o las claves.")


def get(tok, ruta, **q):
    url = "https://oauth.reddit.com" + ruta + ("?" + urllib.parse.urlencode(q) if q else "")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Authorization": "bearer " + tok})
    for intento in range(3):
        try:
            return json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 429 and intento < 2: time.sleep(10); continue
            raise
        finally:
            time.sleep(1.1)  # muy por debajo del límite de 100 peticiones/minuto


def comentarios(tok, pid):
    d = get(tok, f"/comments/{pid}", sort="top", limit=COMENTARIOS, depth=1)
    out = []
    for c in d[1]["data"]["children"]:
        if c["kind"] != "t1" or c["data"].get("stickied"): continue
        out.append(dict(autor=c["data"].get("author"), score=c["data"].get("score"), texto=c["data"].get("body", "")[:1200]))
    return out[:COMENTARIOS]


def post_dict(p):
    return dict(sub=p["subreddit"], id=p["id"], titulo=p["title"], autor=p.get("author"), score=p["score"],
                n_coment=p["num_comments"], flair=p.get("link_flair_text"),
                fecha=datetime.fromtimestamp(p["created_utc"], timezone.utc).strftime("%Y-%m-%d %H:%M"),
                url="https://www.reddit.com" + p["permalink"], enlace=p.get("url"),
                texto=(p.get("selftext") or "")[:3000])


def main():
    args = sys.argv[1:]
    tok = token()
    if "--post" in args:  # leer un post concreto
        u = args[args.index("--post") + 1]
        pid = u.split("/comments/")[1].split("/")[0]
        d = get(tok, f"/comments/{pid}", sort="top", limit=COMENTARIOS, depth=1)
        p = post_dict(d[0]["data"]["children"][0]["data"]); p["comentarios"] = comentarios(tok, pid)
        print(json.dumps(p, ensure_ascii=False, indent=1)); return
    ahora = time.time()
    est = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    dias = float(args[args.index("--dias") + 1]) if "--dias" in args else None
    desde = ahora - dias * 86400 if dias else est.get("ultima", ahora - 4 * 86400)
    vistos = set(est.get("vistos", []))
    res = []
    for sub in SUBS:
        lst = get(tok, f"/r/{sub}/top", t="week", limit=100)["data"]["children"]
        cand = [c["data"] for c in lst if c["data"]["created_utc"] >= desde and c["data"]["score"] >= MIN_SCORE
                and c["data"]["id"] not in vistos and not c["data"].get("stickied")]
        cand.sort(key=lambda p: -p["score"])
        for p in cand[:POR_SUB]:
            d = post_dict(p); d["comentarios"] = comentarios(tok, p["id"]); res.append(d)
    hoy = datetime.now().strftime("%Y-%m-%d")
    (DATOS / f"{hoy}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# Radar Reddit — crudo {hoy}", f"Desde {datetime.fromtimestamp(desde).strftime('%Y-%m-%d %H:%M')} · {len(res)} posts", ""]
    for p in res:
        md += [f"## [{p['sub']}] {p['titulo']}", f"{p['score']} votos · {p['n_coment']} coment. · {p['fecha']} · {p['flair'] or ''} · {p['url']}",
               (f"Enlace: {p['enlace']}" if p['enlace'] and 'reddit.com' not in p['enlace'] else ""), "", p["texto"], ""]
        for c in p["comentarios"]:
            md.append(f"- ({c['score']}) {c['texto'][:600].replace(chr(10), ' ')}")
        md.append("")
    (DATOS / f"{hoy}.md").write_text("\n".join(md), encoding="utf-8")
    est = dict(ultima=ahora, vistos=(list(vistos) + [p["id"] for p in res])[-2000:])
    ESTADO.write_text(json.dumps(est), encoding="utf-8")
    print(f"OK {len(res)} posts -> {DATOS / (hoy + '.md')}")


if __name__ == "__main__":
    main()
