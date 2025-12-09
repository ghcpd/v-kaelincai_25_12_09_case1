from pathlib import Path
p=Path(r'C:\Users\v-kaelincai\AppData\Local\Programs\Python\Python314\Lib\site-packages\httpcore\__init__.py')
s=p.read_text()
old='for __name in __all__:\n    if not __name.startswith("__"):\n        setattr(__locals[__name], "__module__", "httpcore")  # noqa\n'
new=('for __name in __all__:\n'
     '    if not __name.startswith("__"):\n'
     '        obj = __locals[__name]\n'
     '        try:\n'
     '            setattr(obj, "__module__", "httpcore")  # noqa\n'
     '        except Exception:\n'
     '            # skip non-assignable exports\n'
     '            pass\n')
if old in s:
    s=s.replace(old,new)
    p.write_text(s)
    print('patched')
else:
    print('pattern not found')
