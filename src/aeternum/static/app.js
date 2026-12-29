"use strict";
const form=document.getElementById("ask-form"),question=document.getElementById("question"),send=document.getElementById("send"),conversation=document.getElementById("conversation"),status=document.getElementById("status"),mode=document.getElementById("mode");
const suggestions=[...document.querySelectorAll("[data-question]")];
function addTurn(kind,title,body,citations=[]){
  const turn=document.createElement("article");turn.className="turn"+(kind==="user"?" user":"");
  const heading=document.createElement("h2");heading.textContent=title;
  const content=document.createElement("p");content.textContent=body;
  turn.append(heading,content);
  if(citations.length){
    const list=document.createElement("ul");list.className="sources";
    for(const citation of citations){
      const ref=citation.reference,item=document.createElement("li");
      item.textContent="Fonte de teste: "+ref.work+" · "+ref.locator+" · edição "+ref.edition;
      list.append(item);
    }
    turn.append(list);
  }
  conversation.append(turn);
  turn.scrollIntoView({block:"nearest",behavior:"smooth"});
}
function busy(value){send.disabled=value;question.disabled=value;suggestions.forEach(button=>button.disabled=value);}
async function ask(text){
  if(!text.trim()||send.disabled)return;
  addTurn("user","Você",text);question.value="";busy(true);
  status.className="status";status.textContent="Consultando dados fictícios...";
  try{
    const response=await fetch("/api/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question:text})});
    const result=await response.json();
    if(!response.ok)throw new Error(result.error||"Não foi possível responder.");
    addTurn("assistant","Aeternum · simulação",result.answer,result.citations);
    status.textContent=result.status==="answered"?"Referências de teste verificadas.":"Sem resposta validada.";
  }catch(error){status.className="status error";status.textContent=error.message||"Falha na conexão local.";}
  finally{busy(false);question.focus();}
}
form.addEventListener("submit",event=>{event.preventDefault();ask(question.value);});
suggestions.forEach(button=>button.addEventListener("click",()=>ask(button.dataset.question)));
fetch("/api/config").then(response=>{if(!response.ok)throw new Error("config");return response.json();}).then(config=>{mode.textContent=config.generation_mode==="ollama-local"?"LLM local · dados fictícios":"Modo extrativo · dados fictícios";}).catch(()=>{mode.textContent="Conexão local indisponível";});
