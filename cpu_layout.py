"""Logical-CPU isolation; no assumptions about P/E-core numbering."""
def partition(allowed):
    allowed=sorted(set(allowed))
    if len(allowed)<4:return allowed,allowed
    reserved=max(1,min(4,len(allowed)//4))
    return allowed[:-reserved],allowed[-reserved:]

def isolate_main():
    try:
        import psutil
        process=psutil.Process();original=process.cpu_affinity()
        main,aux=partition(original)
        process.cpu_affinity(main)
        return {'main':main,'aux':aux,'original':original,'isolated':main!=aux}
    except Exception as exc:
        return {'main':[],'aux':[],'original':[],'isolated':False,'error':str(exc)}

def restore(layout):
    if layout.get('original'):
        try:
            import psutil
            psutil.Process().cpu_affinity(layout['original'])
        except Exception:pass
