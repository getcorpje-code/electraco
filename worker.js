import {Container} from '@cloudflare/containers'
export class Electra extends Container {
  defaultPort = 3000
  sleepAfter = '10m'
  enableInternet = false
  envVars = {ELECTRA_PUBLIC_ORIGIN:'https://electra-industries.getserviceslive.workers.dev',INITIAL_PASSWORD:this.env.INITIAL_PASSWORD || ''}
  #queue = Promise.resolve()
  #epoch = ''
  async fetch(req) {
    const result = this.#queue.then(()=>this.#serve(req))
    this.#queue = result.then(()=>{},()=>{this.#epoch=''})
    return result
  }
  async #serve(req) {
    if (!this.container.running) await this.startAndWaitForPorts(3000, {instanceGetTimeoutMS:60000,portReadyTimeoutMS:20000,waitInterval:1000})
    const storage = this.ctx.storage
    const sql = storage.sql
    const internal = async (action,body) => {
      const r = await this.containerFetch('http://container/',{
        method:'POST',body,headers:{'x-electra-internal':action,'x-electra-epoch':this.#epoch}
      })
      if (!r.ok) throw Error('Container unavailable')
      return r
    }
    const save = async () => {
      const data = await (await internal('save')).arrayBuffer()
      if (!data.byteLength || data.byteLength>32*1024*1024) throw Error('Snapshot size outside pilot limits')
      storage.transactionSync(()=>{
        sql.exec('DELETE FROM snapshots')
        for(let i=0;i<data.byteLength;i+=524288)
          sql.exec('INSERT INTO snapshots VALUES (?,?)',i,data.slice(i,i+524288))
      })
      await storage.sync()
    }
    const current = await (await internal('probe')).text()
    if (!current || current!==this.#epoch) {
      sql.exec('CREATE TABLE IF NOT EXISTS snapshots (pos INTEGER PRIMARY KEY, part BLOB NOT NULL)')
      const parts = sql.exec('SELECT part FROM snapshots ORDER BY pos').toArray()
      this.#epoch = await (await internal('restore',new Blob(parts.map(p=>p.part)))).text()
      if (!parts.length) await save()
    }
    const headers = new Headers(req.headers)
    headers.delete('x-electra-internal')
    headers.set('x-electra-epoch',this.#epoch)
    headers.set('host',new URL(req.url).host)
    const res = await this.containerFetch(new Request(req,{headers,redirect:'manual'}))
    if (!['GET','HEAD','OPTIONS'].includes(req.method)) await save()
    return res
  }
}
export default {
  async fetch(req,env) {
    if (!env.INITIAL_PASSWORD || req.headers.has('upgrade')) return new Response(null,{status:503})
    try {return await env.ERP.getByName('electra').fetch(req)}
    catch {return new Response('Service unavailable',{status:503})}
  }
}
