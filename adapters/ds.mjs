import {read,infer,finish} from './port.mjs'
import * as NativeToolRegistry from '@deepseek-ai/dsh-tool-registry-native'
import LlmRuntime,{createUserMessage,LlmAdapter} from '@deepseek-ai/dsh-llm'
import {Context} from '@deepseek-ai/cordis'
import AgentRegistry from '@deepseek-ai/dsh-agent'
import AgentLoop from '@deepseek-ai/dsh-agent-loop'
import SessionProjectionRegistry from '@deepseek-ai/dsh-session-projection'
import SessionStore from '@deepseek-ai/dsh-session-store'
import PersistedSessionDataService from '@deepseek-ai/dsh-session-data-persisted'
import SystemPrompt from '@deepseek-ai/dsh-system-prompt'
import ToolRuntime from '@deepseek-ai/dsh-tools'
const {task,model}=await read()
class Port extends LlmAdapter{
 async resolveModel(provider,id){return {provider,id,name:id}}
 async *stream(options){
 const messages=options.messages.map(m=>({role:m.role,content:m.content.map(x=>x.text).join('')}))
 const {text,input,output}=await infer(messages)
 yield {type:'block-start',index:0,blockType:'text'}
 yield {type:'text-delta',index:0,text}
 yield {type:'block-end',index:0,block:{type:'text',text}}
 yield {type:'usage',usage:{inputTokens:input,outputTokens:output}}
 yield {type:'finish',reason:{kind:'stop'}}
 }
}
const ctx=new Context()
for(const plugin of [LlmRuntime,SessionStore,PersistedSessionDataService,SessionProjectionRegistry,SystemPrompt,ToolRuntime,NativeToolRegistry,AgentRegistry])await ctx.plugin(plugin)
await ctx.plugin(AgentLoop,{})
ctx.llm.registerAdapter(['supervisor'],new Port())
const agent=await ctx.agentLoop.create('g62',{provider:'supervisor',model})
agent.followup(createUserMessage({content:[{type:'text',text:task}],source:{kind:'user'}}))
await agent.whenIdle()
const events=agent.session.snapshotEvents();
if(events.at(-1)?.data?.reason?.kind!=="completed")throw Error("held");
finish(events.findLast(e=>e.type==="assistant/message").data.message.content[0].text)
