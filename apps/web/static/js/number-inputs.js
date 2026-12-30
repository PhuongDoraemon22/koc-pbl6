// Vietnamese number presentation; API/FormData values retain decimal-dot units.
const states=new WeakMap();
let installed=false;
const excluded=/phone|telephone|tax.?code|tax.?id|account.?number|identity|cccd|postal|otp|pin|(?:^|_)year(?:$|_)|fiscal_year/i;
const integerFormat=new Intl.NumberFormat('vi-VN',{maximumFractionDigits:0});

export function numericPresetValues(name,label,min='',max='',step='1'){
  const text=`${name||''} ${label||''}`.toLocaleLowerCase('vi');
  const lower=min===''?-Infinity:Number(min),upper=max===''?Infinity:Number(max),size=step==='any'?0:Number(step||1);
  let values;
  if(name==='target_cpm')values=[10000,20000,30000,50000,100000];
  else if(/views?\b|lượt xem|impression|reach/.test(text))values=[10000,50000,100000,500000,1000000];
  else if(/usd|apify|charge/.test(text))values=[0.05,0.1,0.25,0.5,1,2,5];
  else if(/percent|percentage|share|_rate\b|target_er|tỷ trọng|phần trăm|\brate\b|\ber\b|mape|confidence|%/.test(text))values=[1,3,5,10,15,20,25,50,75,100];
  else if(/engagement|tương tác/.test(text))values=[1000,5000,10000,50000,100000];
  else if(/orders?|đơn hàng|mục tiêu đơn/.test(text))values=[100,500,1000,5000,10000];
  else if(/million|_vnd|amount_vnd|triệu|ngân sách|báo giá|số tiền|chi phí|doanh thu|đơn giá/.test(text))values=[1,5,10,20,50,100];
  else if(/post|bài đăng|bài mỗi|content_count|số lượng nội dung/.test(text))values=[20,50,100,200,500];
  else if(/koc|creator|count|quantity|số lượng|số koc|mẫu mỗi/.test(text))values=[1,3,5,10,20,50,100];
  else values=[1,5,10,20,50,100];
  const seen=new Set();
  return values.filter(value=>{
    if(!Number.isFinite(value)||value<lower||value>upper||seen.has(value))return false;
    if(size>0&&Math.abs((value-Number(min||0))/size-Math.round((value-Number(min||0))/size))>1e-7)return false;
    seen.add(value);return true;
  }).slice(0,6);
}

export function parseVietnameseNumber(value){
  if(typeof value==='number')return Number.isFinite(value)?value:null;
  const text=String(value??'').trim().replace(/[\s\u00a0\u202f]/g,'');
  if(!text||!/^[-+]?\d[\d.,]*$/.test(text))return null;
  let normalized;
  if(text.includes(',')){
    if(!/^[-+]?(?:\d+|\d{1,3}(?:\.\d{3})+),\d*$/.test(text))return null;
    normalized=text.replaceAll('.','').replace(',','.');
  }else if(/^[-+]?\d{1,3}(?:\.\d{3})+$/.test(text))normalized=text.replaceAll('.','');
  else if(/^[-+]?\d+(?:\.\d*)?$/.test(text))normalized=text;
  else return null;
  const number=Number(normalized);
  if(!Number.isFinite(number)||Math.abs(number)>Number.MAX_SAFE_INTEGER)return null;
  return number;
}

export function formatVietnameseNumber(value,fractionDigits){
  if(value==null||value==='')return '';
  const number=Number(value);if(!Number.isFinite(number))return '';
  return new Intl.NumberFormat('vi-VN',{minimumFractionDigits:fractionDigits??0,maximumFractionDigits:fractionDigits??10}).format(number);
}

function canonicalNumber(value){
  if(value==null||String(value).trim()==='')return null;
  const number=Number(value);return Number.isFinite(number)&&Math.abs(number)<=Number.MAX_SAFE_INTEGER?number:null;
}

export function readNumericInput(input){
  const state=states.get(input);
  if(!state)return ['number','range'].includes(input?.type)?canonicalNumber(input.value):parseVietnameseNumber(input?.value);
  // A script assigning .value uses canonical HTML number units. User edits are
  // captured before application listeners and recorded with the formatted value.
  return input.value===state.displayed?state.number:canonicalNumber(input.value)??parseVietnameseNumber(input.value);
}

export function setNumericInput(input,value){
  if(!input)return;
  input.value=value==null?'':String(value);
  sync(input);
}

function validation(input,number){
  let message='';
  if(input.value.trim()&&number==null)message='Chỉ nhập số; dùng dấu phẩy cho phần thập phân.';
  else if(number!=null){
    const min=input.getAttribute('min'),max=input.getAttribute('max'),step=input.getAttribute('step');
    if(min!==null&&number<Number(min))message=`Nhập số từ ${formatVietnameseNumber(min)} trở lên.`;
    else if(max!==null&&number>Number(max))message=`Nhập số không vượt quá ${formatVietnameseNumber(max)}.`;
    else if(step!=='any'){
      const size=Number(step||1),quotient=(number-Number(min||0))/size;
      if(size>0&&Math.abs(quotient-Math.round(quotient))>1e-7*Math.max(1,Math.abs(quotient)))message=`Nhập số theo bước ${formatVietnameseNumber(size)}.`;
    }
  }
  const state=states.get(input);
  if(message)input.setCustomValidity(message);
  else if(state?.ownError&&input.validationMessage===state.ownError)input.setCustomValidity('');
  if(state)state.ownError=message;
}

function sync(input,userEdit=false){
  const state=states.get(input);if(!state)return;
  const raw=input.value,caret=input.selectionStart,atEnd=caret===raw.length;
  const number=userEdit?parseVietnameseNumber(raw):readNumericInput(input);
  let displayed=raw;
  if(number!==null){
    const fraction=userEdit?(raw.includes(',')?raw.split(',')[1]:!/^[-+]?\d{1,3}(?:\.\d{3})+$/.test(raw)&&raw.includes('.')?raw.split('.')[1]:undefined):undefined;
    displayed=formatVietnameseNumber(number,fraction===undefined?undefined:Math.min(10,fraction.length));
    if(userEdit&&/[,.]$/.test(raw))displayed+=',';
    input.value=displayed;
    if(userEdit&&document.activeElement===input){
      let position=displayed.length;
      if(!atEnd){
        const digits=(raw.slice(0,caret).match(/\d/g)||[]).length;
        let seen=0;position=0;
        for(let i=0;i<displayed.length;i++){if(/\d/.test(displayed[i]))seen++;position=i+1;if(seen>=digits)break;}
        if(raw[caret-1]===','&&displayed.includes(','))position=displayed.indexOf(',')+1;
      }
      input.setSelectionRange(position,position);
    }
  }else if(!raw.trim())input.value=displayed='';
  state.number=number;state.displayed=displayed;
  validation(input,number);
  if(state.equivalent){
    const dong=number==null?null:number*(state.unit==='million'?1000000:1);
    state.equivalent.textContent=dong==null?'':`Tương đương ${integerFormat.format(dong)} đồng`;
  }
}

function enhance(input){
  if(states.has(input)||input.type!=='number'||excluded.test(input.name||input.id||''))return;
  const value=canonicalNumber(input.value),label=(input.labels?.[0]?.textContent||input.getAttribute('aria-label')||'').trim();
  const state={number:value,displayed:formatVietnameseNumber(value)};
  states.set(input,state);input.dataset.numberInput='';
  input.type='text';input.inputMode=input.step==='any'||Number(input.step||1)<1?'decimal':'numeric';
  input.value=state.displayed;
  input.classList.add('vi-number-input');
  const money=!/percent|ratio|share|rate/i.test(input.name)&&(/million|_vnd|amount_vnd/i.test(input.name)||/triệu|ngân sách|báo giá|số tiền|chi phí|đơn giá|doanh thu/i.test(label));
  if(money)state.unit=/million/i.test(input.name)||/triệu/i.test(label)?'million':'dong';
  const values=numericPresetValues(input.name,label,input.min,input.max,input.step);
  if(values.length){
    const extra=document.createElement('span');extra.className='vi-number-extra';
    const choices=document.createElement('span');choices.className='vi-number-presets';choices.setAttribute('role','group');choices.setAttribute('aria-label',`Chọn nhanh ${label||'giá trị'}`);
    for(const value of values){
      const button=document.createElement('button');button.type='button';button.className='vi-number-preset';
      button.textContent=money&&state.unit==='million'?`${formatVietnameseNumber(value)} triệu`:/percent|percentage|share|_rate\b|target_er|tỷ trọng|phần trăm|\brate\b|\ber\b|mape|confidence|%/i.test(`${input.name} ${label}`)?`${formatVietnameseNumber(value)}%`:/usd/i.test(`${input.name} ${label}`)?`${formatVietnameseNumber(value,2)} USD`:formatVietnameseNumber(value);
      button.disabled=input.disabled||input.readOnly;
      button.addEventListener('click',event=>{
        event.preventDefault();event.stopPropagation();input.value=String(value);sync(input);
        input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));input.focus();
      });choices.append(button);
    }
    extra.append(choices);
    if(money){state.equivalent=document.createElement('small');state.equivalent.className='vi-number-equivalent';extra.append(state.equivalent);}
    input.after(extra);state.extra=extra;
  }
  sync(input);
}

export function initializeNumericInputs(root=document){
  if(installed)return;installed=true;
  const visit=node=>{
    if(node.nodeType!==1)return;
    if(node.matches?.('input[type="number"]'))enhance(node);
    node.querySelectorAll?.('input[type="number"]').forEach(enhance);
  };
  visit(root.documentElement||root);
  new MutationObserver(changes=>{
    for(const change of changes){
      if(change.type==='childList')change.addedNodes.forEach(visit);
      else if(states.has(change.target)){
        const input=change.target,state=states.get(input);
        state.extra?.querySelectorAll('button').forEach(button=>button.disabled=input.disabled||input.readOnly);
        sync(input);
      }
    }
  }).observe(root.documentElement||root,{childList:true,subtree:true,attributes:true,attributeFilter:['disabled','readonly','min','max','step','required']});
  root.addEventListener('input',event=>{if(states.has(event.target)&&!event.isComposing)sync(event.target,true);},true);
  root.addEventListener('change',event=>{if(states.has(event.target))sync(event.target,true);},true);
  root.addEventListener('focusin',event=>{if(states.has(event.target))sync(event.target);},true);
  root.addEventListener('focusout',event=>{if(states.has(event.target))sync(event.target);},true);
  root.addEventListener('compositionend',event=>{if(states.has(event.target))sync(event.target,true);},true);
  root.addEventListener('submit',event=>{
    if(!validateNumericForm(event.target)){
      event.preventDefault();event.stopImmediatePropagation();event.target.reportValidity();
    }
  },true);
  root.addEventListener('formdata',event=>{
    for(const input of event.target.elements||[]){
      if(!states.has(input)||!input.name||input.disabled)continue;
      sync(input);const number=readNumericInput(input);
      if(number!==null)event.formData.set(input.name,String(number));
    }
  },true);
  root.addEventListener('reset',event=>queueMicrotask(()=>{
    for(const input of event.target.elements||[])if(states.has(input)){
      const state=states.get(input);state.displayed='';sync(input);
    }
  }),true);
}

export function validateNumericForm(form){
  let valid=true;
  for(const input of form.elements||[]){
    if(!states.has(input)||input.disabled)continue;
    sync(input);if(!input.checkValidity())valid=false;
  }
  return valid;
}
