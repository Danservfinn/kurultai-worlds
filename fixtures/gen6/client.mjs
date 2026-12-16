import {createInterface} from "node:readline";
for await (const line of createInterface({input: process.stdin})) {
    const {ack, result} = JSON.parse(line);
    const reply = Array.isArray(result)
      ? {op:"act", data:{verify:true, expedite:true, request_owner:true}}
      : {op:"sql", data:"select n,t,kind from events order by n desc limit 2"};
    console.log(JSON.stringify({ack,...reply}));
}
