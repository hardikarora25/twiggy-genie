import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, friendlyError, money, request, streamChat } from './api'

afterEach(()=>vi.unstubAllGlobals())
describe('API transport',()=>{
  it('keeps bearer tokens in headers and handles structured failures',async()=>{
    const fetcher=vi.fn().mockResolvedValue(new Response(JSON.stringify({error:{code:'budget_exceeded',message:'Budget exceeded'}}),{status:409,headers:{'Content-Type':'application/json'}}))
    vi.stubGlobal('fetch',fetcher)
    await expect(request('/api/cart','test-token')).rejects.toMatchObject({status:409,code:'budget_exceeded'})
    expect(fetcher.mock.calls[0][1].headers.Authorization).toBe('Bearer test-token')
    expect(fetcher.mock.calls[0][0]).not.toContain('test-token')
  })
  it('parses split SSE frames and requires a final result',async()=>{
    const body={reply:'Ready',events:[],cart:null}
    const encoded=new TextEncoder().encode(`event: delta\ndata: {"text":"Ready"}\n\nevent: done\ndata: ${JSON.stringify(body)}\n\n`)
    vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(new ReadableStream({start(c){c.enqueue(encoded.slice(0,18));c.enqueue(encoded.slice(18));c.close()}}),{status:200})))
    const observed:string[]=[]
    expect((await streamChat('token','hello',undefined,(event)=>observed.push(event))).reply).toBe('Ready')
    expect(observed).toEqual(['delta','done'])
  })
  it('distinguishes failed login from expired sessions',()=>{
    expect(friendlyError(new ApiError(401,'unauthorized','Invalid email or password.'))).toBe('Invalid email or password.')
    expect(friendlyError(new ApiError(401,'unauthorized','Valid bearer token required.'))).toContain('session expired')
  })
  it('surfaces interrupted streams safely',async()=>{
    vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response('event: delta\ndata: {"text":"Hi"}\n\n',{status:200})))
    await expect(streamChat('token','hi',undefined,()=>{})).rejects.toBeInstanceOf(ApiError)
    expect(money(30000)).toContain('300')
  })
})
