import io, zipfile, sqlite3, re, os, secrets
from fastapi import Request
from fastapi.responses import Response
from server import app, DB, DATA, init, conn, create_user

epoch = None
docs = DATA/'documents'
docs.mkdir(exist_ok=True)

@app.middleware("http")
async def snapshots(request: Request, call_next):
    global epoch
    action = request.headers.get('x-electra-internal')
    if action == 'probe':
        return Response(epoch or '')
    if action == 'restore':
        epoch = None
        raw = await request.body()
        for p in [DB, DATA/(DB.name+'-wal'), DATA/(DB.name+'-shm'), *docs.iterdir()]:
            p.unlink(missing_ok=True)
        if raw:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                DB.write_bytes(archive.read('db'))
                for name in archive.namelist():
                    if re.fullmatch('[a-f0-9]{32}', name):
                        (docs/name).write_bytes(archive.read(name))
        init()
        if not raw:
            with conn() as c:
                create_user(c,'admin','Electra Management','Management',os.environ['INITIAL_PASSWORD'])
        epoch = secrets.token_hex(24)
        return Response(epoch)
    if not epoch or request.headers.get('x-electra-epoch') != epoch:
        return Response(status_code=503)
    if action == 'save':
        buf = io.BytesIO()
        with zipfile.ZipFile(buf,'w') as archive:
            with conn() as source, sqlite3.connect(':memory:') as target:
                source.backup(target)
                archive.writestr('db',target.serialize())
            for p in docs.iterdir():
                archive.write(p,p.name)
        return Response(buf.getvalue())
    return await call_next(request)
