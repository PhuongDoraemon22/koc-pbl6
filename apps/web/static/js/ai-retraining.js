import { api, escape as e, icons, toast } from './ui.js';
import { table, number } from './marketing/components.js';

const endpoint='/api/v1/ai/retraining';
const tasks={content_category:'Phân loại ngành',sentiment:'Cảm xúc',er_forecast:'Dự báo hiệu quả'};
const states={requested:'Đã gửi',in_review:'Đang đối chiếu',training:'Đang huấn luyện',completed:'Đã có model mới',rejected:'Chưa thực hiện',cancelled:'Đã rút'};
const next={requested:['in_review','rejected'],in_review:['training','rejected'],training:['completed','rejected']};
const stamp=value=>value?new Date(value).toLocaleString('vi-VN'):'Chưa có';
const options=(values,labels)=>values.map(value=>`<option value="${e(value)}">${e(labels[value]||value)}</option>`).join('');

export class RetrainingWorkspace {
  constructor(main){
    this.main=main;this.sequence=0;this.query={page:1,status:''};
    this.dialog=document.createElement('dialog');this.dialog.className='workbench-dialog operation-dialog';document.body.append(this.dialog);
    main.addEventListener('click',event=>{
      if(!this.active||this.busy)return;
      const open=event.target.closest('[data-retraining-open]');if(open)this.open(open.dataset.retrainingOpen);
      if(event.target.closest('[data-retraining-refresh]'))this.refresh();
      const page=event.target.closest('[data-retraining-page]');if(page){this.query.page+=Number(page.dataset.retrainingPage);this.refresh();}
    });
    main.addEventListener('change',event=>{
      if(!this.active||this.busy)return;
      if(event.target.matches('[data-retraining-filter]')){this.query={page:1,status:event.target.value};this.refresh();}
      if(event.target.matches('[data-retraining-campaign]'))this.loadActuals(event.target.value).catch(error=>this.error(error));
    });
    main.addEventListener('submit',event=>{if(this.active&&event.target.matches('[data-retraining-create]')){event.preventDefault();this.create(event.target);}});
    this.dialog.addEventListener('cancel',event=>{event.preventDefault();this.closeDialog();});
    this.dialog.addEventListener('click',event=>{
      if(event.target.closest('[data-retraining-close]'))this.closeDialog();
      if(event.target.closest('[data-retraining-reload]'))this.reloadDialog();
    });
    this.dialog.addEventListener('change',()=>this.syncFields());
    this.dialog.addEventListener('submit',event=>{event.preventDefault();this.command(event.target);});
    window.addEventListener('beforeunload',event=>{if(this.active&&!this.canLeave(false)){event.preventDefault();event.returnValue='';}});
  }
  formDirty(form,baseline){return !!form&&JSON.stringify([...new FormData(form)])!==baseline;}
  dialogDirty(){return this.dialog.open&&this.formDirty(this.dialog.querySelector('form'),this.dialogBaseline);}
  canLeave(ask=true){
    if(!this.active)return true;if(this.busy)return false;
    const dirty=this.dialogDirty()||this.formDirty(this.main.querySelector('[data-retraining-create]'),this.createBaseline);
    if(dirty&&(!ask||!confirm('Rời màn hình và bỏ phần yêu cầu đang nhập?')))return false;
    if(dirty){
      const form=this.main.querySelector('[data-retraining-create]');if(form)this.createBaseline=JSON.stringify([...new FormData(form)]);
      const review=this.dialog.querySelector('form');if(review)this.dialogBaseline=JSON.stringify([...new FormData(review)]);
    }
    return true;
  }
  cancel(){this.sequence++;this.active=false;this.dialog.close();}
  closeDialog(){if(this.busy||(this.dialogDirty()&&!confirm('Bỏ ghi chú xử lý chưa lưu?')))return false;this.dialog.close();return true;}
  error(error){const target=this.main.querySelector('[data-retraining-error]');if(target){target.textContent=error.message;target.hidden=false;}}
  async render(profile,{campaignId=''}={}){
    this.sequence++;this.active=true;this.profile=profile;this.admin=profile.role==='system_admin';this.campaignId=campaignId;this.busy=false;
    this.main.innerHTML=`<header class="studio-page-heading"><div><p class="studio-eyebrow">DỮ LIỆU VÀ MÔ HÌNH</p><h1>Yêu cầu huấn luyện lại</h1><p>Theo dõi vấn đề, nguồn dữ liệu và phiên bản model xử lý yêu cầu.</p></div><button class="btn o s" data-retraining-refresh>Cập nhật</button></header><p class="form-error" data-retraining-error role="alert" hidden></p><section data-retraining-create-slot></section><section class="card operation-section"><div class="studio-section-title"><h2>Hàng đợi</h2><label>Trạng thái<select class="inp" data-retraining-filter><option value="">Tất cả</option>${options(Object.keys(states),states)}</select></label></div><p class="studio-muted">Admin đối chiếu trước khi train. Hệ thống chỉ tạo yêu cầu tự động khi đủ chuỗi tuần có bản đo đúng kỳ vượt ngưỡng. Trạng thái huấn luyện không tự khởi chạy Colab hoặc phát sinh phí.</p><div data-retraining-list aria-live="polite">Đang tải...</div></section>`;
    this.main.querySelector('[data-retraining-filter]').value=this.query.status;icons();
    try{if(['marketing','marketing_manager'].includes(profile.role))await this.paintCreate(campaignId);}catch(error){this.error(error);}
    await this.refresh();
  }
  async paintCreate(campaignId){
    const version=this.sequence;const data=await api(this.profile.role==='marketing_manager'?'/api/v1/studio/portfolio':'/api/v1/studio/campaigns?page_size=12');if(!this.active||version!==this.sequence)return;
    let rows=data.items.filter(row=>this.profile.role!=='marketing'||row.owner_id===this.profile.id);
    if(campaignId&&!rows.some(row=>row.id===campaignId)){
      const context=await api(`/api/v1/studio/campaigns/${encodeURIComponent(campaignId)}/manual`);
      if(!this.active||version!==this.sequence)return;
      rows.push(context.campaign);
    }
    const slot=this.main.querySelector('[data-retraining-create-slot]');
    slot.innerHTML=`<section class="card operation-section"><h2>Gửi vấn đề cần đối chiếu</h2><form class="workbench-form" data-retraining-create><div class="workbench-form-grid"><label>Chức năng<select class="inp" name="task">${options(Object.keys(tasks),tasks)}</select></label><label>Chiến dịch gần đây (không bắt buộc)<select class="inp" name="campaign_id" data-retraining-campaign><option value="">Vấn đề dữ liệu chung</option>${rows.map(row=>`<option value="${e(row.id)}" ${row.id===campaignId?'selected':''}>${e(row.name)}</option>`).join('')}</select></label></div><label>Bản đo đính kèm<select class="inp" name="actual_id" data-retraining-actual><option value="">Không đính kèm</option></select></label><label>Vấn đề, dữ liệu và bằng chứng bạn đã đối chiếu<textarea class="inp" rows="4" name="reason" required minlength="10" maxlength="2000" placeholder="Mô tả caption bị phân ngành sai, nguồn cần bổ sung hoặc bản đo cần đối chiếu..."></textarea></label><p class="studio-muted">Yêu cầu chưa xác nhận model sai hoặc ngưỡng sai lệch đã vượt. Admin kiểm tra nguồn, nhãn và dữ liệu trước khi đưa vào huấn luyện.</p><button class="btn" type="submit">Gửi yêu cầu</button></form></section>`;
    if(campaignId)await this.loadActuals(campaignId);
    if(!this.active||version!==this.sequence)return;
    const form=this.main.querySelector('[data-retraining-create]');this.createBaseline=JSON.stringify([...new FormData(form)]);
  }
  async loadActuals(campaignId){
    const sequence=this.sequence,version=this.actualVersion=(this.actualVersion||0)+1;const select=this.main.querySelector('[data-retraining-actual]');
    select.innerHTML='<option value="">Không đính kèm</option>';
    if(!campaignId)return;
    const data=await api(`/api/v1/studio/campaigns/${encodeURIComponent(campaignId)}/manual`);
    if(!this.active||this.actualVersion!==version||sequence!==this.sequence)return;
    select.innerHTML+=[...(data.actuals||[])].filter(row=>row.source&&row.measured_from&&row.measured_to).map(row=>`<option value="${e(row.id)}">${e(row.measured_from)} → ${e(row.measured_to)} · ${e(row.source)}</option>`).join('');
  }
  async refresh(){
    const sequence=this.sequence,version=this.refreshVersion=(this.refreshVersion||0)+1;
    try{
      const [data,models,datasets]=await Promise.all([api(endpoint+'?'+new URLSearchParams(this.query),{fresh:true}),this.admin?api('/api/v1/ai/models',{fresh:true}):null,this.admin?api('/api/v1/operations/ai-datasets',{fresh:true}):null]);
      if(!this.active||sequence!==this.sequence||version!==this.refreshVersion)return;
      this.data=data;this.models=models?.models||[];this.datasets=(datasets?.items||[]).filter(row=>row.status==='ready');
      const rows=data.items.map(row=>[`${e(tasks[row.task])}<details><summary>Vấn đề và lịch sử</summary><p>${row.source==='automatic'?'Tự động từ theo dõi dự báo':'Yêu cầu thủ công'}</p><p>${e(row.reason)}</p>${row.automatic_evidence?`<p>Tuần gần nhất: ${e(row.automatic_evidence.latest_complete_week)} · ${number(row.automatic_evidence.mape_weeks)} tuần MAPE vượt ngưỡng · ${number(row.automatic_evidence.coverage_weeks)} tuần độ phủ thấp.</p>`:''}<p>Phiên bản lúc yêu cầu: ${e(row.base_model_version||'Chưa có model active')}</p><p>Model mới: ${e(row.new_model_version||'Chưa có')}</p>${row.history.map(h=>`<p><small>${e(stamp(h.created_at))} · ${e(states[h.status]||h.action)} · ${e(h.actor_id)}</small><br>${e(h.note||'')}</p>`).join('')}</details>`,`${e(row.campaign_name||'Dữ liệu chung')}<br><small>${e(row.company_name||'')}</small>`,e(row.source==='automatic'?'Hệ thống theo dõi':row.requested_by_name||'Hồ sơ không còn'),e(states[row.status]),e(stamp(row.created_at)),(this.admin&&next[row.status])||row.can_cancel?`<button class="btn o s" data-retraining-open="${e(row.id)}">${this.admin?'Đối chiếu / xử lý':'Rút yêu cầu'}</button>`:'Đã chốt']);
      this.main.querySelector('[data-retraining-list]').innerHTML=table(['Chức năng','Chiến dịch','Người gửi','Trạng thái','Ngày gửi',''],rows,'Chưa có yêu cầu trong phạm vi này.')+`<nav class="studio-pagination"><span>${number(data.total)} yêu cầu · Trang ${number(data.page)}</span><div><button class="btn o s" data-retraining-page="-1" ${data.page<=1?'disabled':''}>Trước</button><button class="btn o s" data-retraining-page="1" ${data.page*20>=data.total?'disabled':''}>Sau</button></div></nav>`;
      icons();return true;
    }catch(error){if(this.active&&sequence===this.sequence&&version===this.refreshVersion)this.error(error);return false;}
  }
  async create(form){
    if(this.busy||!form.reportValidity())return;
    const values=Object.fromEntries(new FormData(form));const data={task:values.task,reason:values.reason,campaign_id:values.campaign_id||null,actual_id:values.actual_id||null};
    const key=JSON.stringify(data);if(this.createPending?.key!==key)this.createPending={key,id:crypto.randomUUID()};
    this.busy=true;form.inert=true;
    try{
      await api(endpoint,{method:'POST',data:{...data,request_id:this.createPending.id}});
      form.elements.reason.value='';this.createPending=null;this.createBaseline=JSON.stringify([...new FormData(form)]);
      await this.refresh();toast('Đã gửi yêu cầu để Admin đối chiếu.');
    }catch(error){this.error(error);}finally{this.busy=false;form.inert=false;}
  }
  open(id,{note=null,force=false}={}){
    if(this.busy||(!force&&!this.closeDialog()))return;
    const row=this.data.items.find(item=>item.id===id);if(!row)return;
    this.current=row;this.commandPending=null;
    const choices=this.admin?(next[row.status]||[]):row.can_cancel?['cancelled']:[];
    const models=this.models.filter(model=>model.task===row.task&&model.local_ready&&model.sources_ready&&Date.parse(model.manifest.trained_at)>=Date.parse(row.created_at));
    this.dialog.innerHTML=`<div class="dialog-title"><h2>${e(tasks[row.task])} · ${e(states[row.status])}</h2><button class="icon-btn" type="button" data-retraining-close aria-label="Đóng">×</button></div><p>${e(row.reason)}</p>${choices.length?`<form class="workbench-form" data-retraining-review><label>Bước xử lý<select class="inp" name="status">${options(choices,states)}</select></label>${row.task==='content_category'?`<label data-retraining-field="dataset_id">Dữ liệu đã duyệt cho lượt train<select class="inp" name="dataset_id"><option value="">Chọn phiên dữ liệu</option>${this.datasets.map(dataset=>`<option value="${e(dataset.id)}">${e(dataset.name)} · ${e(dataset.version)}</option>`).join('')}</select></label>`:''}<label data-retraining-field="new_model_id">Model mới đã kiểm tra<select class="inp" name="new_model_id"><option value="">Chọn model sau lúc gửi yêu cầu</option>${models.map(model=>`<option value="${e(model.id)}">${e(model.version)}</option>`).join('')}</select></label><label>Ghi chú / kết quả đối chiếu<textarea class="inp" rows="4" name="note" maxlength="2000">${e(note||'')}</textarea></label><p class="studio-muted">Hoàn tất phải gắn model cùng tác vụ, train trên Colab sau lúc gửi yêu cầu và có nguồn còn được duyệt. Chưa tự kích hoạt model.</p><p class="form-error" data-retraining-dialog-error role="alert" hidden></p><button class="btn" type="submit">Lưu xử lý</button></form>`:note?`<label>Ghi chú đang nhập được giữ lại<textarea class="inp" rows="4" readonly>${e(note)}</textarea></label>`:''}<button class="btn o s" type="button" data-retraining-reload>Tải trạng thái mới</button>`;
    this.syncFields();this.dialogBaseline=JSON.stringify([...new FormData(this.dialog.querySelector('form')||document.createElement('form'))]);
    if(!this.dialog.open)this.dialog.showModal();icons();
  }
  syncFields(){
    const form=this.dialog.querySelector('form');if(!form)return;
    const status=form.elements.status.value;
    for(const key of ['dataset_id','new_model_id']){
      const field=form.elements[key];if(!field)continue;
      const enabled=key==='dataset_id'?status==='training':status==='completed';field.disabled=!enabled;field.required=enabled;
      field.closest('label').hidden=!enabled;
    }
    form.elements.note.minLength=['completed','rejected'].includes(status)?10:0;
    form.elements.note.required=['completed','rejected'].includes(status);
  }
  async reloadDialog(){
    if(this.busy)return;const id=this.current.id,note=this.dialog.querySelector('[name=note]')?.value||'';
    const form=this.dialog.querySelector('form'),button=this.dialog.querySelector('[data-retraining-reload]');
    this.busy=true;if(form)form.inert=true;button.disabled=true;
    let loaded=false;
    try{loaded=await this.refresh();}finally{this.busy=false;if(form)form.inert=false;button.disabled=false;}
    if(this.active&&loaded)this.open(id,{note,force:true});
  }
  async command(form){
    if(this.busy||!form.reportValidity())return;
    const values=Object.fromEntries(new FormData(form)),row=this.current;
    const data={expected_updated_at:row.updated_at,status:values.status,note:values.note||'',dataset_id:values.dataset_id||null,new_model_id:values.new_model_id||null};
    const key=JSON.stringify(data);if(this.commandPending?.key!==key)this.commandPending={key,id:crypto.randomUUID()};
    this.busy=true;form.inert=true;
    try{await api(`${endpoint}/${encodeURIComponent(row.id)}/commands`,{method:'POST',data:{...data,request_id:this.commandPending.id}});this.dialog.close();await this.refresh();toast('Đã lưu bước xử lý yêu cầu.');}
    catch(error){const box=this.dialog.querySelector('[data-retraining-dialog-error]');box.textContent=error.message;box.hidden=false;}
    finally{this.busy=false;form.inert=false;}
  }
}
