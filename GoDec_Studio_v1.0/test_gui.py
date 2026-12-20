"""Linux/Windows smoke test: launch app, navigate, execute, regenerate and inspect outputs."""
import tkinter as tk
import tempfile,time
from pathlib import Path
from app import Studio

def test():
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk(); app=Studio(root);app.notify.set(False);root.update();app.output.set(tmp)
        for i in range(len(app.pages)):app.show(i);root.update()
        app.show(2);p=app.panels[1];c=p.get_config();c.update(frames=8,size=32,rank=2,iterations=2,repetitions=1,variants=['SVD-H','QR-S']);p.set_config(c)
        app.run([1]);deadline=time.monotonic()+60
        while app.busy and time.monotonic()<deadline:root.update();time.sleep(.04)
        assert not app.busy and app.status.get()=='Completed', app.status.get();folder=app.folders[1];assert (folder/'table_performance.tex').is_file() and (folder/'results.xlsx').is_file(); assert len(p.tree.get_children())==2
        app.run([1],True);deadline=time.monotonic()+60
        while app.busy and time.monotonic()<deadline:root.update();time.sleep(.04)
        assert not app.busy and app.status.get()=='Completed';assert app.folders[1]!=folder and folder.exists();assert (app.folders[1]/'performance_eta.pdf').exists()
        root.destroy();print('GUI smoke test passed: navigation, subprocess, table display, independent result folder and regeneration.')
if __name__=='__main__':test()
