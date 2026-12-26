"""Create a local report from the sealed campaign, without printing RF samples."""
from pathlib import Path
import json
from statistics import mean
import evaluate
import holdover
from analyze_adapt import rows

base=Path(__file__).resolve().parent
report=evaluate.evaluate(base)
s=report["summary"]
def pct(x):
    return "NE" if x is None else f"{x*100:+.2f}"
def values(b):
    return "/".join(str(a["strict"]) for a in b["arms"])
def record_table(lines, heads):
    lines.extend(["","| "+" | ".join(heads)+" |","|"+"---|"*len(heads)])
def push(lines,cell):
    lines.append("| "+" | ".join(str(x) for x in cell)+" |")
def timing(points):
    result=holdover.compare(points)
    def fmt(k):
        z=result["matched"][k]
        return f"{z['median_us']:.3f} / {z['p95_us']:.3f} / {z['below_2us']}" if z["n"] else "NE"
    return [result["eligible"],result["active"],fmt("live"),fmt("frozen"),fmt("prior")]
lines=["# Validación independiente de recepción LTE", "",
       "La serie se fijó antes de abrir el puerto. Se usó la misma placa ESP32-S3 con MicroCore y el módulo lte_joint ya cargado. Sin transmisiones ni perfiles celulares. Cada intento comenzó con una búsqueda nueva, sin reiniciar la placa. La serie evalúa capturas nuevas en un solo receptor y entorno.",
       "", "[Protocolo](protocol.md) · [Huellas previas](protocol.json) · [Manifiesto](manifest.json) · [Procedencia](PROVENANCE.md) · [Resultados](results.json)",
       "", "## Adquisición y seguimiento",
       "", "A corresponde a 2165000 kHz y B a 2165040 kHz. Cada fila representa un intento, incluidos los que no llegaron al seguimiento. La confirmación de referencia exige al menos una ventana PBCH estricta con el brazo 0. La activación es la primera ventana con el reloj alternativo activo. NE indica que el dato no es evaluable."]
record_table(lines,["Intento","Origen","Estado","PBCH 0","Activación (s)","Ajustes","Ventanas activas","Cobertura activa","Rivales"])
dec=[];hold=[];points=[];metrics=[];coverage=[]
for row in report["sessions"]:
    tag=str(row["order"])+row["channel"]
    t=row.get("tracking")
    if t is None:
        push(lines,[tag,row["source"],row["state"],"No","NE","NE","NE","NE","NE"])
        continue
    a=t["active"]
    push(lines,[tag,row["source"],row["state"],"Sí" if row["confirmed"] else "No",t["first_active"] or "NE",t["statuses"].get("fit",0),a["n"],str(a["covered"])+"/"+str(a["buffers"]),t["rivals"]])
    w=a["comparisons"]["1_vs_0"]["windows"]
    pairs="/".join(str(w[x]) for x in ("win","loss","both_success","both_failure"))
    dec.append([tag,values(t["all_windows"]),values(a),pairs,pct(t["primary"]["mean"]),values(t["final_60s"])])
    text=(base/row["log"]).read_text(encoding="utf-8-sig")
    q=holdover.observations(text,True)["points"]
    points.extend(q)
    hold.append([tag]+timing(q))
    clocks=[(int(r["sec"]),r["status"],int(r["active"])) for r in rows(text,"S5")]
    b=[r for r in rows(text,"BUF") if r["active"]=="1"]
    coverage.append([tag,sum(x[1]=="fit" for x in clocks),len(b),*[sum(r["valid"][i]=="1" for r in b) for i in range(4)]])
    metrics.append(dict(session=tag,activation_s=next((float(r["age"]) for r in rows(text,"S5") if r["active"]=="1"),None),count_sf5=len(clocks),count_sf0=len(list(rows(text,"REF")))))
lines.extend(["",f"Con inicio de seguimiento {s['started']}/{s['attempts']}. Sesiones completas {s['complete']}/{s['started']}. Confirmación de referencia {s['confirmed']}/{s['attempts']}. Sin adquisición {s['no_acquisition']}. Fallos técnicos {s['technical']}.",
              "", "## Decodificación sobre capturas compartidas", "",
              "El orden de los brazos es SF0 con portadora fija, SF5 con portadora fija, SF0 con mediana y SF5 con mediana. La columna G/P/A/N compara SF5 contra SF0 a portadora fija y cuenta ganancias, pérdidas, ambos válidos y ninguno válido. Cada ventana exige las dos tramas válidas, coherencia entre bloques, CRC válidos y controles negativos limpios. La última columna solo evalúa el punto de 60 segundos."])
record_table(lines,["Intento","Total /12","Activas","G/P/A/N","Δ pp","Final 60 s"])
for line in dec: push(lines,line)
record_table(lines,["Intento","Ajustes","Capturas activas","Válidas 0","Válidas 1","Válidas 2","Válidas 3"])
for line in coverage: push(lines,line)
lines.extend(["",f"Estimación principal con igual peso por sesión evaluable ({s['primary']['evaluable_sessions']} sesiones, {s['primary']['windows']} ventanas) de {pct(s['primary']['mean'])} puntos porcentuales. Sensibilidad sobre todas las activas de {pct(s['sensitivity']['mean'])} puntos. Las observaciones sucesivas no son independientes.",
              "", "## Pérdida de referencias en reproducción", "",
              "A los 15 segundos se congelan la pendiente y el intercepto del control. Se predice cada observación posterior antes de incorporarla. Cada columna indica mediana y percentil 95 del error absoluto en microsegundos, seguidos del número de errores menores de 2 µs. El denominador es el número con predictor previo activo. Se conservan las capturas originales centradas por el reloj en vivo. El ensayo no reproduce un apagón físico ni mide decodificación durante un apagón."])
record_table(lines,["Intento o intervalo","Elegibles","Con modelo","SF0 vivo","SF0 congelado","SF5 previo"])
for line in hold: push(lines,line)
for name,lo,hi in evaluate.BINS:push(lines,[name]+timing([p for p in points if lo<=p["elapsed"]<hi]))
push(lines,["Total"]+timing(points))
report["additional"]=dict(sessions=metrics,holdover=holdover.compare(points))
lines.extend(["","## Reproducción local","","Ejecutar `python -B evaluate.py` desde esta carpeta para verificar las huellas y reproducir el análisis. `python -B report.py` genera este documento y los datos ampliados. Conservar las trazas en local. El capturador rechaza la sobrescritura de la serie."])
(base/"results.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
(base/"REPORT.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
with (base/"REPORT.md").open("a",encoding="utf-8") as out: out.write((base/"CIERRE.md").read_text(encoding="utf-8-sig"))
