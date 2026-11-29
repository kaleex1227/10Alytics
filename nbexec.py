"""Tiny notebook executor: runs cells in one namespace, captures stdout and
matplotlib figures, writes a pre-executed .ipynb (no Jupyter needed)."""
import json, io, sys, base64, contextlib
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt

def run(cells, out_path):
    ns, nb_cells, n = {}, [], 0
    for kind, src in cells:
        src = src.strip('\n')
        if kind == 'md':
            nb_cells.append({"cell_type":"markdown","id":f"cell-{len(nb_cells) + 1:02d}","metadata":{},
                             "source":src.splitlines(True)}); continue
        n += 1; buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            exec(compile(src, f'<cell {n}>', 'exec'), ns)
        outs = []
        if buf.getvalue():
            outs.append({"output_type":"stream","name":"stdout","text":buf.getvalue().splitlines(True)})
        for num in plt.get_fignums():
            fig = plt.figure(num); b = io.BytesIO()
            fig.savefig(b, format='png', dpi=110, bbox_inches='tight')
            outs.append({"output_type":"display_data","metadata":{},
                         "data":{"image/png":base64.b64encode(b.getvalue()).decode(),"text/plain":["<Figure>"]}})
        plt.close('all')
        nb_cells.append({"cell_type":"code","id":f"cell-{len(nb_cells) + 1:02d}","execution_count":n,"metadata":{},
                         "outputs":outs,"source":src.splitlines(True)})
    nb = {"cells":nb_cells,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},
          "language_info":{"name":"python"}},"nbformat":4,"nbformat_minor":5}
    with open(out_path, 'w') as f:      # every cell has a unique id, as notebook format 4.5 requires
        json.dump(nb, f, indent=1)
    return ns
