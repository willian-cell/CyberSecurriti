"""Encerra somente o launcher desta pasta por um evento local do Windows."""
import hashlib
import os
from pathlib import Path

class StopEvent:
    def __init__(self, create=False, namespace=""):
        self.handle=None
        if os.name!='nt':return
        import ctypes
        from ctypes import wintypes
        self.api=ctypes.WinDLL('kernel32',use_last_error=True)
        self.api.CreateEventW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.BOOL,wintypes.LPCWSTR]
        self.api.CreateEventW.restype=wintypes.HANDLE
        self.api.OpenEventW.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.LPCWSTR]
        self.api.OpenEventW.restype=wintypes.HANDLE
        self.api.SetEvent.argtypes=[wintypes.HANDLE]
        self.api.SetEvent.restype=wintypes.BOOL
        self.api.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
        self.api.WaitForSingleObject.restype=wintypes.DWORD
        self.api.CloseHandle.argtypes=[wintypes.HANDLE]
        name='Local\\LabV1_'+hashlib.sha256((str(Path(__file__).resolve().parent).lower()+namespace).encode()).hexdigest()[:20]
        if create:
            self.handle=self.api.CreateEventW(None,True,False,name)
            if ctypes.get_last_error()==183:
                self.close()
                raise RuntimeError('O laboratório desta pasta já está em execução.')
            if not self.handle:raise OSError('Não foi possível criar o controle de encerramento.')
        else:self.handle=self.api.OpenEventW(0x0002,False,name)
    def stopped(self):return bool(self.handle and self.api.WaitForSingleObject(self.handle,0)==0)
    def stop(self):return bool(self.handle and self.api.SetEvent(self.handle))
    def close(self):
        if self.handle:self.api.CloseHandle(self.handle);self.handle=None

if __name__=='__main__':
    event=StopEvent(namespace=os.environ.get("LAB_CONTROL_NAMESPACE", ""))
    try:print('Encerramento solicitado.' if event.stop() else 'Nenhum launcher ativo nesta pasta. Se iniciou manualmente, use Ctrl+C.')
    finally:event.close()
