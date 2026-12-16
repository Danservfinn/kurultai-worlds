import {Agent} from "@mariozechner/pi-agent-core";
import {createAssistantMessageEventStream} from "@mariozechner/pi-ai";
import {read,infer,finish} from "./port.mjs";
const {task,model}=await read();
const agent=new Agent({
 initialState:{model:{id:model,api:"openai-responses",provider:"openai",reasoning:true},tools:[],thinkingLevel:"medium"},
 streamFn:async (_,context)=>{
 const messages=context.messages.map(m=>({role:m.role,content:m.content.map(c=>c.text).join("")}));
 if(context.systemPrompt) messages.unshift({role:"system",content:context.systemPrompt});
 const {text,input,output}=await infer(messages);
 const stream=createAssistantMessageEventStream();
 const message={role:"assistant",content:[{type:"text",text}],api:"openai-responses",provider:"openai",model,stopReason:"stop",timestamp:Date.now(),
 usage:{input,output,totalTokens:input+output,cacheRead:0,cacheWrite:0,cost:{input:0,output:0,total:0,cacheRead:0,cacheWrite:0}}};
 stream.push({type:"start",partial:message});
 stream.push({type:"done",reason:"stop",message});
 return stream;
 }});
await agent.prompt(task);
const final=agent.state.messages.at(-1);
if(final?.stopReason!=="stop")throw Error("held");
finish(final.content[0].text);
