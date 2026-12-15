export function send(type, data = {}){
  parent.postMessage({isStreamlitMessage:true, type:"streamlit:"+type, ...data}, "*");
}
