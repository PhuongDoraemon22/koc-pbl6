import {api,escape as e,icons,toast} from './ui.js';
import {table,number} from './marketing/components.js';

const base='/api/v1/ai/monitoring';
const labels={er_percent:'ER (%)',views:'Lượt xem',engagements:'Tương tác',clicks:'Lượt nhấp'};
const pct=value=>value==null?'Chưa đủ dữ liệu':`${number(Number(value)*100)}%`;
const deviation=(value,threshold)=>pct(value)+(value!=null&&Math.abs(value)>threshold?'<br><span class="chip tint-e">Vượt ngưỡng</span>':'');
const fields=[['deviation_threshold','Cảnh báo sai lệch (%)',1,100],['mape_threshold','MAPE vượt ngưỡng trong 3 tuần (%)',1,100],['coverage_threshold','Độ phủ dưới ngưỡng trong 4 tuần (%)',10,99],['min_weekly_samples','Số bản đo tối thiểu mỗi tuần',1,1000]];

export class MonitoringWorkspace {
  constructor(main){
    this.main=main;this.version=0;this.company='';
    main.addEventListener('click',event=>{
      if(!this.active||this.busy)return;
      if(event.target.closest('[data-monitor-refresh]')&&this.canLeave())this.load();
      if(event.target.closest('[data-monitor-tick]')&&this.canLeave())this.tick();
      if(event.target.closest('[data-monitor-queue]')){
        const nav=document.querySelector('[data-view=ai-retraining]');if(nav)nav.click();else location.hash='/ai-retraining';
      }
    });
    main.addEventListener('change',event=>{
      if(!this.active||!event.target.matches('[data-monitor-company]'))return;
      if(!this.canLeave()){event.target.value=this.company;return;}
      this.company=event.target.value;this.load();
    });
    main.addEventListener('submit',event=>{if(this.active&&event.target.matches('[data-monitor-policy]')){event.preventDefault();this.save(event.target);}});
    window.addEventListener('beforeunload',event=>{if(this.active&&!this.canLeave(false)){event.preventDefault();event.returnValue='';}});
  }
  canLeave(ask=true){
    if(!this.active)return true;if(this.busy)return false;
    const form=this.main.querySelector('[data-monitor-policy]');
    const current=form?JSON.stringify([...new FormData(form)]):null;
    if(form&&current!==this.baseline){
      if(!ask||!confirm('Rời màn hình và bỏ ngưỡng đang chỉnh?'))return false;
      this.baseline=current;
    }
    return true;
  }
  cancel(){this.active=false;this.version++;}
  render(profile){this.active=true;this.profile=profile;this.admin=profile.role==='system_admin';this.load();}
  async load(){
    const version=++this.version;
    this.main.innerHTML='<p class="studio-loading" role="status">Đang tải theo dõi mô hình...</p>';
    try{
      const data=await api(base+(this.company?'?company_id='+encodeURIComponent(this.company):''),{fresh:true});
      if(!this.active||version!==this.version)return;this.data=data;this.paint();
    }catch(error){if(this.active&&version===this.version)this.main.innerHTML=`<p class="form-error" role="alert">${e(error.message)}</p><button class="btn o" data-monitor-refresh>Thử lại</button>`;}
  }
  paint(){
    const d=this.data,p=d.policy;
    const policyFields=fields.map(([key,label,min,max])=>`<label>${label}<input class="inp" name="${key}" type="number" min="${min}" max="${max}" step="${key==='min_weekly_samples'?1:.1}" required value="${e(key==='min_weekly_samples'?p[key]:Number((p[key]*100).toFixed(6)))}"></label>`).join('');
    const paired=d.items.filter(row=>row.actual_value!=null).length;
    this.main.innerHTML=`<header class="studio-page-heading"><div><p class="studio-eyebrow">CHẤT LƯỢNG MÔ HÌNH</p><h1>Theo dõi dự báo và học lại</h1><p>Đối chiếu dự báo đã lưu trước chiến dịch với Actual có nguồn, cùng KOC và đúng kỳ.</p></div><button class="btn o s" data-monitor-refresh>Cập nhật</button></header>${this.admin?`<label>Doanh nghiệp<select class="inp" data-monitor-company><option value="">Toàn hệ thống</option>${d.companies.map(c=>`<option value="${e(c.id)}" ${c.id===this.company?'selected':''}>${e(c.name)}</option>`).join('')}</select></label>`:''}<p class="form-error" data-monitor-error role="alert" hidden></p><section class="card operation-section"><h2>Trạng thái dữ liệu</h2><p>${number(d.items.length)} dự báo gần nhất · ${number(paired)} đã ghép Actual · ${number(d.weeks.length)} dòng chỉ số theo tuần.</p>${!d.items.length?'<p class="wb tint-d">Chưa có dự báo model đủ điều kiện được lưu. ER lịch sử và kịch bản nhập tay không được đưa vào tính sai số AI.</p>':''}<p class="studio-muted">${d.worker_enabled?(d.worker_status?.state==='error'?'Lần đối chiếu gần nhất gặp lỗi; hệ thống sẽ thử lại sau 5 phút.':d.worker_status?.last_success_at?'Tự đối chiếu mỗi 5 phút. Lần thành công gần nhất: '+e(new Date(d.worker_status.last_success_at).toLocaleString('vi-VN'))+'.':'Tác vụ đang thực hiện lượt đối chiếu đầu tiên.'):'Tác vụ định kỳ chưa chạy trên máy chủ này.'} Khi đủ bằng chứng vượt ngưỡng, hệ thống tạo yêu cầu để Admin đối chiếu; không tự train hoặc kích hoạt model.</p><div class="campaign-row-actions">${this.admin?'<button class="btn o s" data-monitor-tick>Đối chiếu bản đo mới</button>':''}<button class="btn o s" data-monitor-queue>Mở hàng đợi huấn luyện</button></div></section><section class="card operation-section"><h2>Ngưỡng theo dõi</h2>${this.admin&&this.company?`<form class="workbench-form" data-monitor-policy><div class="workbench-form-grid">${policyFields}</div><p class="studio-muted">Chỉ xét các tuần đã kết thúc, liên tiếp, cùng phiên bản model và đủ số bản đo. Thay ngưỡng có nhật ký.</p><button class="btn" type="submit">Lưu ngưỡng</button></form>`:`<p>Cảnh báo sai lệch trên ${pct(p.deviation_threshold)}; MAPE trên ${pct(p.mape_threshold)} trong 3 tuần liên tiếp, hoặc độ phủ dưới ${pct(p.coverage_threshold)} trong 4 tuần liên tiếp; tối thiểu ${number(p.min_weekly_samples)} bản đo/tuần.</p>${this.admin?'<p class="studio-muted">Chọn doanh nghiệp để chỉnh ngưỡng.</p>':''}`}</section><section class="card operation-section"><h2>Chỉ số theo tuần</h2>${table(['Tuần bắt đầu','Model','Chỉ số','Bản đo','MAPE','Bias','Độ phủ khoảng'],d.weeks.map(w=>[e(w.week_start),e(w.model_version),e(labels[w.metric]||w.metric),number(w.samples),pct(w.mape),pct(w.bias),pct(w.coverage)]),'Chưa có tuần với cặp Predicted/Actual đủ nguồn.')}<p class="studio-muted">${e(d.metric_note)} Độ phủ đo trên khoảng model đã lưu; chưa tự chứng minh khoảng được hiệu chỉnh.</p></section><section class="card operation-section"><h2>Dự báo và bản đo cùng kỳ</h2>${table(['Chiến dịch','Kỳ đo','Chỉ số','Dự báo / khoảng','Actual','Sai lệch','Nguồn'],d.items.map(row=>[e(row.campaign_name),`${e(row.measured_from)} → ${e(row.measured_to)}`,e(labels[row.metric]||row.metric),`${number(row.prediction)} [${number(row.lower_bound)}–${number(row.upper_bound)}]`,number(row.actual_value),deviation(row.relative_error,p.deviation_threshold),e(row.source||'Chưa có bản đo đúng kỳ')]),'Chưa có dự báo đủ điều kiện.')}<p class="studio-muted">Dự báo đầu tiên của mỗi model/KOC/kỳ đo được giữ nguyên. Actual là bản đo do người phụ trách nhập, chưa được xác minh độc lập; không cộng các kỳ chồng lặp.</p></section><section class="card operation-section"><h2>Cảnh báo đã tạo</h2>${table(['Tuần','Chỉ số','Yêu cầu'],d.alerts.map(a=>[e(a.week_start),e(labels[a.metric]||a.metric),e(a.request_id||'Đang đối chiếu')]),'Chưa có chuỗi tuần vượt ngưỡng đủ bằng chứng.')}</section>`;
    const form=this.main.querySelector('[data-monitor-policy]');this.baseline=form?JSON.stringify([...new FormData(form)]):null;icons();
  }
  error(error){const target=this.main.querySelector('[data-monitor-error]');if(target){target.textContent=error.message;target.hidden=false;}}
  async save(form){
    if(this.busy||!form.reportValidity())return;
    const values=Object.fromEntries(new FormData(form)),data={company_id:this.company,expected_updated_at:this.data.policy.updated_at};
    for(const [key] of fields)data[key]=Number(values[key])/(key==='min_weekly_samples'?1:100);
    const key=JSON.stringify(data);if(this.pending?.key!==key)this.pending={key,id:crypto.randomUUID()};
    this.busy=true;form.inert=true;
    try{await api(base+'/policy',{method:'POST',data:{...data,request_id:this.pending.id}});this.pending=null;this.baseline=JSON.stringify([...new FormData(form)]);await this.load();toast('Đã lưu ngưỡng theo dõi.');}
    catch(error){this.error(error);}finally{this.busy=false;form.inert=false;}
  }
  async tick(){
    if(this.busy)return;this.busy=true;
    try{const result=await api(base+'/reconcile',{method:'POST',data:{}});await this.load();toast(`Đã ghép ${number(result.paired_outcomes)} bản đo; tạo ${number(result.new_requests)} yêu cầu mới.`);}
    catch(error){this.error(error);}finally{this.busy=false;}
  }
}
