"use strict";
const form=document.getElementById("ask-form"),question=document.getElementById("question"),send=document.getElementById("send"),conversation=document.getElementById("conversation"),status=document.getElementById("status"),mode=document.getElementById("mode");
let pilotMode=false,experimentalMode=false;
const asked=[];
const suggestions=[...document.querySelectorAll("[data-question]")];
function make(tag,className,text){const node=document.createElement(tag);if(className)node.className=className;if(text!==undefined)node.textContent=text;return node;}
const NOTE_AUTHORS={kardec:"Kardec",translator:"tradutor",mixed:"Kardec e tradutor"};
function sourceCard(citation){
  const ref=citation.reference,card=make("details","source"),pages=ref.page_start===ref.page_end?"p. "+ref.page_start:"p. "+ref.page_start+"–"+ref.page_end;
  const place=ref.locator.startsWith("Questão")?ref.locator:"Parágrafo sem número · "+ref.section;
  card.append(make("summary","",ref.work+" · "+place+" · "+pages));
  const body=make("div","source-body");
  for(const segment of citation.segments){const line=make("p","segment");line.append(make("span","role",segment.role),document.createTextNode(segment.text));body.append(line);}
  for(const note of citation.footnotes)body.append(make("p","footnote","Nota "+note.number+" ("+(NOTE_AUTHORS[note.author]||"autoria a confirmar")+"): "+note.text));
  for(const note of citation.curation_notes){
    const french=note.french_reference;
    body.append(make("p","curation","Nota de curadoria"+(note.passage?" sobre “"+note.passage+"”":"")+": "+note.detail+(french?" Francês: «"+french.passage+"» (p. "+french.pdf_page+" do PDF da BnF).":"")+(note.edition_check==="pendente_10a_edicao"?" Falta conferir com a 10ª edição.":"")));
  }
  body.append(make("p","edition",ref.author+", trad. "+ref.translator+". "+ref.edition+". "+ref.chapter+(ref.section?", "+ref.section:"")+". Situação: "+(ref.editorial_status==="human_approved"?"aprovado por revisão humana.":"comparado por IA, sem aprovação humana.")));
  const original=ref.original_reference;
  if(original&&original.source.startsWith("https://gallica.bnf.fr/")){
    const link=make("a","",original.edition+(original.pages.length?" · p. "+original.pages.join(", ")+" do PDF":""));link.href=original.source;link.target="_blank";link.rel="noopener noreferrer";
    const line=make("p","edition","Original francês: ");line.append(link);body.append(line);
  }
  card.append(body);return card;
}
function addExperimentalTurn(result){
  const turn=make("article","turn");turn.append(make("h2","","Aeternum · experimental"),make("p","",result.answer));
  if(result.citations.length){
    const box=make("div","sources");box.append(make("p","sources-title",result.status==="sources_only"?"Trechos encontrados":"Fontes consultadas"));
    for(const citation of result.citations){const card=sourceCard(citation);if(result.status==="sources_only"&&box.children.length===1)card.open=true;box.append(card);}
    turn.append(box,make("p","disclosure",result.disclosure));
  }
  conversation.append(turn);turn.scrollIntoView({block:"start",behavior:"smooth"});
}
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
  status.className="status";status.textContent=experimentalMode?"Buscando nas fontes e refletindo. Em computadores modestos pode levar alguns minutos...":pilotMode?"Consultando o acervo piloto...":"Consultando dados fictícios...";
  try{
    const response=await fetch("/api/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(experimentalMode?{question:text,history:asked.slice(-3)}:{question:text})});
    const result=await response.json();
    if(!response.ok)throw new Error(result.error||"Não foi possível responder.");
    if(result.corpus_profile==="kardec-experimental"){
      asked.push(text.slice(0,500));addExperimentalTurn(result);
      status.textContent={answered:"Resposta gerada por IA. Abra as fontes para conferir.",sources_only:"Trechos literais, sem redação por IA.",insufficient_context:"Sem fonte suficiente no acervo experimental."}[result.status]||"";
      return;
    }
    const isPilot=result.corpus_profile==="kardec-pilot";
    addTurn("assistant",isPilot?"Aeternum · piloto doutrinário":"Aeternum · simulação",result.answer,result.citations,isPilot);
    status.textContent=result.status==="answered"?(isPilot?"Síntese e referência verificadas.":"Identidades das referências verificadas."):result.status==="insufficient_context"?"Pergunta fora da cobertura atual.":"Sem resposta validada.";
  }catch(error){status.className="status error";status.textContent=error.message||"Falha na conexão local.";}
  finally{busy(false);question.focus();}
}
form.addEventListener("submit",event=>{event.preventDefault();ask(question.value);});
suggestions.forEach(button=>button.addEventListener("click",()=>ask(button.dataset.question)));
fetch("/api/config").then(response=>{if(!response.ok)throw new Error("config");return response.json();}).then(config=>{pilotMode=config.corpus_profile==="kardec-pilot";experimentalMode=config.corpus_profile==="kardec-experimental";
if(experimentalMode){
  mode.textContent=(config.generation_mode==="ollama-local"?"LLM local":"Somente trechos")+" · experimental";mode.classList.add("experimental");
  const notice=document.getElementById("notice");notice.classList.add("experimental");
  notice.replaceChildren(make("strong","","Acervo experimental, ainda não aprovado por revisão humana."),document.createTextNode(" São "+config.records+" registros de O Livro dos Espíritos (parte das questões 1 a 100), comparados com as fontes por IA"+(config.human_approved?"; "+config.human_approved+" já aprovados por uma pessoa":"")+". As respostas podem conter erros: abra as fontes e confira. Não substitui atendimento profissional."));
  document.querySelector(".suggestions").hidden=true;question.placeholder="Pergunte com as suas palavras...";
  document.title="Aeternum — Acervo experimental";return;
}
mode.textContent=(config.generation_mode==="ollama-local"?"LLM local":"Modo extrativo")+(pilotMode?" · piloto doutrinário":" · dados fictícios");
if(pilotMode){document.getElementById("notice").textContent="Piloto local: questões 1–3 de Kardec, sínteses próprias em português, sem revisão doutrinária humana. Não é uma tradução literal nem atendimento em produção.";
const labels=["O que é Deus?","O que é o infinito?"];suggestions.forEach((button,i)=>{button.textContent=labels[i];button.dataset.question=labels[i];});question.placeholder="Pergunte sobre as questões 1 a 3...";}
}).catch(()=>{mode.textContent="Conexão local indisponível";});
