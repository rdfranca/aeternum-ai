"use strict";
const form=document.getElementById("ask-form"),question=document.getElementById("question"),send=document.getElementById("send"),conversation=document.getElementById("conversation"),status=document.getElementById("status"),mode=document.getElementById("mode");
let pilotMode=false;
const suggestions=[...document.querySelectorAll("[data-question]")];
function addTurn(kind,title,body,citations=[],isPilot=pilotMode){
  const turn=document.createElement("article");turn.className="turn"+(kind==="user"?" user":"");
  const heading=document.createElement("h2");heading.textContent=title;
  const content=document.createElement("p");content.textContent=body;
  turn.append(heading,content);
  if(citations.length){
    const list=document.createElement("ul");list.className="sources";
    for(const citation of citations){
      const ref=citation.reference,item=document.createElement("li");
      item.textContent=(isPilot?"Fonte piloto: ":"Fonte de teste: ")+ref.work+" · "+ref.locator+" · edição "+ref.edition+(ref.content_type?" · "+ref.content_type:"");
      if(isPilot&&ref.source&&ref.source.startsWith("https://fr.wikisource.org/")){const link=document.createElement("a");link.href=ref.source;link.target="_blank";link.rel="noopener noreferrer";link.textContent=" Ver original francês";item.append(link);}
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
  status.className="status";status.textContent=pilotMode?"Consultando o acervo piloto...":"Consultando dados fictícios...";
  try{
    const response=await fetch("/api/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question:text})});
    const result=await response.json();
    if(!response.ok)throw new Error(result.error||"Não foi possível responder.");
    const isPilot=result.corpus_profile==="kardec-pilot";
    addTurn("assistant",isPilot?"Aeternum · piloto doutrinário":"Aeternum · simulação",result.answer,result.citations,isPilot);
    status.textContent=result.status==="answered"?(isPilot?"Síntese e referência verificadas.":"Identidades das referências verificadas."):result.status==="insufficient_context"?"Pergunta fora da cobertura atual.":"Sem resposta validada.";
  }catch(error){status.className="status error";status.textContent=error.message||"Falha na conexão local.";}
  finally{busy(false);question.focus();}
}
form.addEventListener("submit",event=>{event.preventDefault();ask(question.value);});
suggestions.forEach(button=>button.addEventListener("click",()=>ask(button.dataset.question)));
fetch("/api/config").then(response=>{if(!response.ok)throw new Error("config");return response.json();}).then(config=>{pilotMode=config.corpus_profile==="kardec-pilot";
mode.textContent=(config.generation_mode==="ollama-local"?"LLM local":"Modo extrativo")+(pilotMode?" · piloto doutrinário":" · dados fictícios");
if(pilotMode){document.getElementById("notice").textContent="Piloto local: questões 1–3 de Kardec, sínteses próprias em português, sem revisão doutrinária humana. Não é uma tradução literal nem atendimento em produção.";
const labels=["O que é Deus?","O que é o infinito?"];suggestions.forEach((button,i)=>{button.textContent=labels[i];button.dataset.question=labels[i];});question.placeholder="Pergunte sobre as questões 1 a 3...";}
}).catch(()=>{mode.textContent="Conexão local indisponível";});
