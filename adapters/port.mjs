import {createInterface} from 'node:readline';
const lines=createInterface({input:process.stdin})[Symbol.asyncIterator]();
export async function read(){return JSON.parse((await lines.next()).value)}
let called=false;
export async function infer(messages){
 if(called)throw Error('second inference');
 called=true;
 console.log(JSON.stringify({messages}));
 return await read();
}
export function finish(text){
 if(!called || !text)throw Error("missing completion");
 process.stdout.write(JSON.stringify({decision:JSON.parse(text)})+"\n",()=>process.exit(0));
}
