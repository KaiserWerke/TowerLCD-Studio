"""Build-PC smoke test of packaged imports/assets; does not launch USB or edit settings."""
import json,sys
from pathlib import Path
def run(output):
    report={'ok':False,'imports':[]}
    try:
        import importlib,os
        for name in ('PIL.Image','PySide6.QtWidgets','PySide6.QtGui','psutil','pywinusb.hid','numpy','pyaudiowpatch',
                     'winrt.windows.media.control','winrt.windows.storage.streams','tzdata'):
            importlib.import_module(name);report['imports'].append(name)
        from PIL import Image
        from PySide6.QtWidgets import QApplication
        from PySide6.QtGui import QImage
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        app=QApplication.instance() or QApplication(['TowerLCD build self-test'])
        assert not QImage(480,128,QImage.Format_RGB888).isNull()
        assert Image.new('RGB',(480,128)).size==(480,128)
        from setup_ui import available_starters,starter_config
        from display_orientation import projected,ORIENTATIONS,canvas_size
        from preset_gallery import thumbnail
        name,design=next(iter(available_starters()))
        for orientation in ORIENTATIONS[:2]:
            cfg=projected(starter_config(design,orientation))
            preview=thumbnail(cfg.get('background','#101010'),cfg['layers'],'Dashboard',orientation,(480,128))
            assert preview.size==canvas_size(cfg),'Preset orientation render had the wrong size'
        report['preset_render']='passed'
        from assurance_runtime import CrashWindow,diagnostic_report
        import assurance_recovery
        import tempfile
        with tempfile.TemporaryDirectory(prefix='towerlcd-smoke-') as td:
            window=CrashWindow()
            assert not window.record(0,'Worker exited')
            assert not window.record(1,'Playback watchdog timeout')
            assert window.record(2,'Worker exited')
            d=diagnostic_report(td,{'secret':'PRIVATE'},{'profile':'PRIVATE','error':'PRIVATE'},True)
            assert 'PRIVATE' not in json.dumps(d)
        report['assurance']='passed'
        from sensor_provider import helper_path,PrivateReader
        from startup_runtime import resolve_tool
        from sensor_data import parse_lhm
        p=helper_path()
        assert p and p.is_file(),'Integrated helper missing'
        assert Path(__file__).with_name('TowerLCD.ico').is_file()
        assert Path(__file__).with_name('Startup.ps1').is_file()
        assert Path(__file__).with_name('assets').is_dir()
        assert all(resolve_tool(n) for n in ('ffmpeg','ffprobe')),'Bundled media tools unavailable'
        import external_process as external
        from sentinel_runtime import CREATE_FLAGS
        frame=external.run([resolve_tool('ffmpeg'),'-nostdin','-v','error','-f','lavfi','-i','color=c=black:s=480x128:r=1','-frames:v','1','-threads','1','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],capture_output=True,timeout=25,creationflags=CREATE_FLAGS)
        assert frame.returncode==0 and len(frame.stdout)==480*128*3,'Bundled FFmpeg render failed'
        report['ffmpeg_render']='passed'
        reader=PrivateReader(path=p)
        try:
            tree,meta=reader.read();values,_,_=parse_lhm(tree)
            report['sensor_protocol']='responded'
            report['sensor_count']=len(values)
        except Exception as exc:
            # Some build PCs do not expose privileged low-level sensors.
            report['sensor_protocol']='unavailable';report['sensor_error']=str(exc)[:180]
        finally:reader.close()
        report['ok']=True
    except Exception as exc:report['error']=repr(exc)
    Path(output).write_text(json.dumps(report,indent=2),encoding='utf-8')
    return 0 if report['ok'] else 1
