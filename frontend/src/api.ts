import type { ChatResult } from './types'

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
export class ApiError extends Error { constructor(public status:number, public code:string, message:string) { super(message) } }
export async function request<T>(path:string, token:string|null, init:RequestInit = {}):Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers:{ ...(init.body ? {'Content-Type':'application/json'} : {}), ...(token ? {Authorization:`Bearer ${token}`} : {}), ...init.headers }, cache:'no-store' })
  if (!response.ok) { let error:{error?:{code?:string;message?:string}} = {}; try { error=await response.json() } catch { /* Non JSON upstream error */ } throw new ApiError(response.status, error.error?.code || 'network_error', error.error?.message || `Request failed (${response.status})`) }
  return response.status === 204 ? undefined as T : response.json()
}
export type StreamHandler = (event:string, data:unknown) => void
export async function streamChat(token:string, message:string, previewId:string|undefined, onEvent:StreamHandler, signal?:AbortSignal):Promise<ChatResult> {
  const response = await fetch(`${API_BASE}/api/chat/stream`, {method:'POST', headers:{Authorization:`Bearer ${token}`,'Content-Type':'application/json','Accept':'text/event-stream'}, body:JSON.stringify({message, ...(previewId ? {preview_id:previewId} : {})}), signal, cache:'no-store'})
  if (!response.ok) { let error:{error?:{code?:string;message?:string}} = {}; try { error=await response.json() } catch {} throw new ApiError(response.status,error.error?.code||'chat_failed',error.error?.message||`Chat failed (${response.status})`) }
  if (!response.body) throw new ApiError(0,'stream_unavailable','Streaming is unavailable. Please retry.')
  const reader=response.body.getReader(), decoder=new TextDecoder()
  let buffer='', final:ChatResult|undefined
  while (true) {
    const {value,done}=await reader.read()
    if (done) break
    buffer += decoder.decode(value,{stream:true}).replace(/\r\n/g,'\n')
    let end:number
    while ((end=buffer.indexOf('\n\n'))>=0) {
      const frame=buffer.slice(0,end); buffer=buffer.slice(end+2)
      const event=frame.match(/^event: (.+)$/m)?.[1]
      const raw=frame.match(/^data: (.+)$/m)?.[1]
      if (!event || !raw) continue
      let data:unknown
      try { data=JSON.parse(raw) } catch { continue }
      onEvent(event,data)
      if (event==='done') final=data as ChatResult
      if (event==='error') throw new ApiError(0,(data as {code?:string}).code||'stream_error',(data as {message?:string}).message||'Chat interrupted')
    }
  }
  if (!final) throw new ApiError(0,'stream_interrupted','Connection ended early. Check your cart and order history before retrying.')
  return final
}
export const money=(paise:number)=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0}).format(paise/100)
export const friendlyError=(error:unknown)=>{ const e=error as ApiError; if (e?.code==='rate_limited') return 'Genie is busy right now. Wait a moment, then try again.'; if (e?.code==='provider_timeout'||e?.code==='turn_timeout') return 'That took too long. Check your cart before retrying.'; if (e?.code==='confirmation_stale'||e?.code==='confirmation_expired') return 'Your preview changed or expired. Ask Genie for a fresh preview.'; if (e?.status===401) return /invalid email or password/i.test(e.message) ? 'Invalid email or password.' : 'Your session expired. Please sign in again.'; return e?.message||'Something went wrong. Please try again.' }
