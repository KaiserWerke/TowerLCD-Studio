"""Independent Tk recovery window. Does not import the Designer/Qt renderer."""
from pathlib import Path
import os
import tkinter as tk
from tkinter import ttk,messagebox
from sentinel_runtime import single_instance,restore_snapshot
from assurance_runtime import safe_state,set_safe_mode,RESET_LABELS,reset_section

def run(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    with single_instance('TowerLCDStudioV1') as acquired:
        w=tk.Tk();w.title('TowerLCD Studio Recovery')
        if not acquired:
            w.withdraw();messagebox.showinfo('Recovery','Close the main Studio window before using independent recovery.');w.destroy();return
        w.geometry('680x510');w.minsize(600,480);w.configure(padx=22,pady=22)
        ttk.Label(w,text='TowerLCD recovery',font=('Segoe UI',23,'bold')).pack(anchor='w')
        ttk.Label(w,text='Restore configuration without opening the Designer. No media, saved preset collections, or USB drivers are removed.',wraplength=600).pack(anchor='w',pady=10)
        status=tk.StringVar()
        def refresh():
            mode=safe_state(root);status.set('Safe mode: '+(mode['reason'] if mode['active'] else 'off'))
        ttk.Label(w,textvariable=status,font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(4,8))
        row=ttk.Frame(w);row.pack(fill='x')
        def mode(on):
            try:set_safe_mode(root,on);refresh()
            except Exception as e:messagebox.showerror('Recovery',str(e))
        ttk.Button(row,text='Enter safe mode',command=lambda:mode(True)).pack(side='left',padx=(0,6))
        ttk.Button(row,text='Exit safe mode',command=lambda:mode(False)).pack(side='left')
        ttk.Label(w,text='Restore a saved configuration').pack(anchor='w',pady=(18,5))
        entries=sorted((root/'backups').glob('snapshot-*'),reverse=True)
        combo=ttk.Combobox(w,state='readonly',values=[p.name for p in entries]);combo.pack(fill='x')
        if entries:combo.current(0)
        def restore():
            i=combo.current()
            if i<0:return
            if not messagebox.askyesno('Restore','Restore this snapshot? A pre-restore copy will be kept.'):return
            try:
                set_safe_mode(root,True)
                safety=restore_snapshot(root,entries[i]);refresh()
                messagebox.showinfo('Restored','Safety copy: '+safety.name+'\nClose this window, reopen Studio and exit safe mode when ready.')
            except Exception as e:messagebox.showerror('Restore failed',str(e));refresh()
        ttk.Button(w,text='Restore selected snapshot',command=restore).pack(anchor='w',pady=5)
        ttk.Label(w,text='Reset a specific section').pack(anchor='w',pady=(14,5))
        sections=list(RESET_LABELS);section=ttk.Combobox(w,state='readonly',values=list(RESET_LABELS.values()));section.current(0);section.pack(fill='x')
        def reset():
            key=sections[section.current()]
            if not messagebox.askyesno('Reset','Reset '+RESET_LABELS[key]+'? The affected files will be archived.'):return
            try:
                set_safe_mode(root,True);safety=reset_section(root,key);refresh()
                messagebox.showinfo('Reset','Safety copy: '+safety.name+'\nReopen Studio to review the reset.')
            except Exception as e:messagebox.showerror('Reset failed',str(e));refresh()
        ttk.Button(w,text='Reset selected section',command=reset).pack(anchor='w',pady=5)
        foot=ttk.Frame(w);foot.pack(fill='x',side='bottom')
        ttk.Button(foot,text='Open data folder',command=lambda:os.startfile(str(root))).pack(side='left')
        ttk.Button(foot,text='Close',command=w.destroy).pack(side='right')
        refresh();w.mainloop()
