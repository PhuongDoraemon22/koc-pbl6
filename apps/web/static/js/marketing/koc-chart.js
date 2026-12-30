import {escape as e} from '../ui.js';
import {number, money} from './components.js';
import { viewsPerPost } from './koc-evidence.js';
const axisValue = (k, axis) => numeric(axis === 'views' ? viewsPerPost(k) :
  axis === 'fee' ? k.avg_fee_million : k.follower_count);

const colors={TikTok:'a',Instagram:'e',Facebook:'c',YouTube:'f'};
const numeric=value=>value==null||String(value).trim()===''||!Number.isFinite(Number(value))||Number(value)<0?null:Number(value);
const upper=value=>{
  const power=10**Math.floor(Math.log10(Math.max(1,value)));
  return [1,2,5,10].map(n=>n*power).find(n=>n>=value)||10*power;
};
const median=values=>{
  const sorted=[...values].sort((a,b)=>a-b),i=Math.floor(sorted.length/2);
  return sorted.length%2?sorted[i]:(sorted[i-1]+sorted[i])/2;
};

export function chartData(rows,requested='auto',total=rows.length) {
  const eligible=axis=>rows.filter(k=>axisValue(k,axis)!==null&&numeric(k.engagement_rate)!==null);
  const priced=eligible('fee');
  const axis=requested==='auto'?(priced.length?'fee':'followers'):['followers','views'].includes(requested)?requested:'fee';
  return {axis,points:axis==='fee'?priced:eligible(axis),total,
    missingFee:rows.filter(k=>numeric(k.avg_fee_million)===null).length,
    missingER:rows.filter(k=>numeric(k.engagement_rate)===null).length,
    automaticFallback:requested==='auto'&&!priced.length};
}

export function priceEngagementMap(rows,{axis='auto',shortlisted=new Set(),scopeLabel='trang kết quả hiện tại',total=rows.length,loading=false,partial=false}={}) {
  const data=chartData(rows,axis,total),fee=data.axis==='fee',points=data.points;
  const horizontal = fee ? 'phí tham khảo (triệu đồng)' : data.axis === 'views' ? 'lượt xem trung bình mỗi bài' : 'số người theo dõi';
  const valueOf = k => axisValue(k, data.axis);
  const choice=(value,label)=>`<button class="btn o s" type="button" data-koc="chart-axis" data-id="${value}" aria-pressed="${data.axis===value}">${label}</button>`;
  const heading=`<div class="koc-map-heading"><div><h2>Bản đồ KOC</h2><p class="studio-muted">So sánh KOC trong ${e(scopeLabel)}. Bấm một điểm để mở hồ sơ; bấm cụm để xem các KOC ở gần nhau.</p></div><div class="campaign-row-actions" role="group" aria-label="Chọn trục bản đồ KOC">${choice('fee','Phí & tương tác')}${choice('followers','Theo dõi & tương tác')}${choice('views','Xem/bài & tương tác')}</div></div>`;
  const coverage=`<p class="koc-map-coverage" role="status">Đang hiển thị <b>${points.length}/${data.total}</b> KOC · ${data.missingFee} chưa có phí tham khảo · ${data.missingER} chưa có tỷ lệ tương tác có nguồn.${loading?' Đang tải các trang còn lại…':''}${partial?' Chưa tải hết danh sách; hiện phần dữ liệu đã nhận. Hãy bấm Cập nhật để thử lại.':''}</p>`;
  const fallback=data.automaticFallback?'<p class="studio-muted">Trang này chưa có đủ báo giá và tỷ lệ tương tác đi cùng nhau. Bản đồ đang dùng số theo dõi và tỷ lệ tương tác có nguồn; phí thiếu vẫn để trống.</p>':'';
  const missing=rows.filter(k=>!points.includes(k));
  const missingRows=missing.length?`<details class="koc-map-missing"><summary>${missing.length} KOC chưa đủ dữ liệu cho trục đang chọn</summary><ul>${missing.map(k=>`<li><button class="btn o s" type="button" data-koc="profile" data-id="${e(k.id)}">${e(k.display_name)}</button><span>${numeric(k.avg_fee_million)===null?'Cần hỏi báo giá':money(k.avg_fee_million)} · Tương tác ${numeric(k.engagement_rate)===null?'chưa có':number(k.engagement_rate)+'%'}</span></li>`).join('')}</ul></details>`:'';
  if(!points.length)return heading+coverage+fallback+'<p class="koc-map-empty">Chưa đủ dữ liệu để vẽ trục này. Bạn có thể đổi trục hoặc mở hồ sơ để xem dữ liệu hiện có.</p>'+missingRows;
  const maxX=upper(Math.max(1,...points.map(k=>valueOf(k)))),maxY=upper(Math.max(1,...points.map(k=>numeric(k.engagement_rate))));
  const spread = points.length > 20 && !fee;
  const scale = ratio => spread ? Math.sqrt(ratio) : ratio;
  const tick = i => spread ? (i/4)**2 : i/4;
  const x=value=>64+608*scale(value/maxX),y=value=>258-206*scale(value/maxY);
  const followerMax=Math.max(1,...points.map(k=>numeric(k.follower_count)||0));
  const middleX=x(median(points.map(k=>valueOf(k)))),middleY=y(median(points.map(k=>Number(k.engagement_rate))));
  const region=`<rect x="${fee?64:middleX}" y="52" width="${fee?middleX-64:672-middleX}" height="${middleY-52}" rx="12" fill="var(--c)" opacity=".25"/>`;
  const grid=[0,1,2,3,4].map(i=>`<line x1="${x(maxX*tick(i))}" x2="${x(maxX*tick(i))}" y1="42" y2="258" stroke="currentColor" opacity=".12"/><line x1="64" x2="682" y1="${y(maxY*tick(i))}" y2="${y(maxY*tick(i))}" stroke="currentColor" opacity=".12"/><text x="${x(maxX*tick(i))}" y="282" text-anchor="middle">${number(maxX*tick(i))}</text><text x="55" y="${y(maxY*tick(i))+4}" text-anchor="end">${number(maxY*tick(i))}%</text>`).join('');
  const mapPoints=points.map(k=>({k,cx:x(valueOf(k)),cy:y(Number(k.engagement_rate))}));
  const clusterDistance=points.length>20?38:24;
  const clusters=[];
  for(const point of mapPoints){
    let cluster=clusters.find(group=>Math.hypot(group.anchorX-point.cx,group.anchorY-point.cy)<clusterDistance);
    if(!cluster){cluster={items:[],anchorX:point.cx,anchorY:point.cy,cx:point.cx,cy:point.cy};clusters.push(cluster);}
    cluster.items.push(point);
    cluster.cx=cluster.items.reduce((sum,item)=>sum+item.cx,0)/cluster.items.length;
    cluster.cy=cluster.items.reduce((sum,item)=>sum+item.cy,0)/cluster.items.length;
  }
  const bubbles=clusters.map(cluster=>{
    const members=cluster.items.map(item=>item.k),count=members.length;
    const cx=cluster.cx,cy=cluster.cy;
    const radius=count>1?Math.min(20,11+2.2*Math.sqrt(count-1)):6+13*Math.sqrt((numeric(members[0].follower_count)||0)/followerMax);
    const platformCounts=new Map();
    for(const member of members)platformCounts.set(member.platform,(platformCounts.get(member.platform)||0)+1);
    const platform=[...platformCounts].sort((a,b)=>b[1]-a[1])[0]?.[0];
    const risky=members.some(member=>Number(member.open_risks)>0);
    const hasShortlisted=members.some(member=>shortlisted.has(member.id));
    const names=members.slice(0,3).map(member=>member.display_name).join(', ');
    const label=count>1?`${count} KOC ở gần nhau · ${names}${count>3?' và các KOC khác':''}`:`${members[0].display_name} · ${horizontal} ${number(valueOf(members[0]))} · Tương tác ${number(members[0].engagement_rate)}% · ${number(members[0].follower_count)} theo dõi`;
    const circle=`<circle cx="${cx}" cy="${cy}" r="${radius}" fill="var(--${colors[platform]||'d'})" fill-opacity=".88" stroke="${risky?'#b14e65':'var(--ln)'}" stroke-width="2.5" ${risky?'stroke-dasharray="4 3"':''}/>`;
    const marker=hasShortlisted?`<circle cx="${cx}" cy="${cy}" r="3" fill="currentColor"/>`:'';
    if(count>1){
      const ids=members.map(member=>String(member.id)).join(',');
      const selectedRing=hasShortlisted?`<circle cx="${cx}" cy="${cy}" r="${radius+3}" fill="none" stroke="currentColor" stroke-width="2"/>`:'';
      return `<g tabindex="0" role="button" data-koc-cluster="${e(ids)}" aria-label="Mở nhóm gồm ${count} KOC"><title>${e(label)} · ${horizontal} ${number(median(members.map(valueOf)))} · Tương tác trung vị ${number(median(members.map(member=>Number(member.engagement_rate))))}%</title>${circle}${selectedRing}<text x="${cx}" y="${cy+4}" text-anchor="middle">${number(count)}</text></g>`;
    }
    const k=members[0];
    return `<g tabindex="0" role="button" data-koc="profile" data-id="${e(k.id)}" aria-label="${e(label)}"><title>${e(label)}</title>${circle}${marker}</g>`;
  }).join('');
  const platforms=[...new Set(points.map(k=>k.platform).filter(Boolean))];
  const roster=`<details class="koc-map-missing" data-map-roster><summary>Danh sách ${points.length} KOC trên bản đồ</summary><div class="koc-map-cluster-note" data-map-cluster-note hidden><span data-map-cluster-label></span><button class="btn o s" type="button" data-koc="map-cluster-clear">Hiện tất cả KOC</button></div><ul>${points.map(k=>`<li data-map-koc="${e(k.id)}"><button class="btn o s" type="button" data-koc="profile" data-id="${e(k.id)}">${e(k.display_name)}</button><span>${horizontal} ${number(valueOf(k))} · Tương tác ${number(k.engagement_rate)}%</span></li>`).join('')}</ul></details>`;
  const clusterNote=clusters.length<points.length?`<span>${clusters.length} cụm điểm · bấm cụm để xem từng KOC</span>`:'';
  return heading+coverage+fallback+`<div class="koc-scatter"><svg data-koc-chart viewBox="0 0 720 306" role="group" aria-label="Bản đồ ${horizontal} và tỷ lệ tương tác có nguồn của KOC trong ${e(scopeLabel)}">${region}${grid}${bubbles}</svg><div class="koc-chart-label"><span>Trục ngang: ${horizontal}</span><span>Trục dọc: Tương tác/bài (%) · Kích thước: số theo dõi</span></div></div><div class="koc-map-legend">${platforms.map(p=>`<span class="chip tint-${colors[p]||'d'}">${e(p)}</span>`).join('')}<span>Nét đứt: có cảnh báo</span><span>Dấu giữa/viền ngoài: có KOC đã chọn</span>${clusterNote}</div><p class="studio-muted">${spread?'Hai trục dùng thang căn bậc hai để tách các điểm gần nhau. ':''}Vùng xanh so sánh với trung vị nhóm đang xem: ${fee?'phí thấp hơn':data.axis==='views'?'lượt xem mỗi bài cao hơn':'số theo dõi cao hơn'} và tỷ lệ tương tác cao hơn. Tỷ lệ tương tác là trung vị (thích + bình luận + chia sẻ)/lượt xem trên tối đa 20 bài có nguồn; hồ sơ ít bài trong 90 ngày dùng lịch sử và được ghi rõ trong hồ sơ. Đây là số liệu mô tả, không phải dự báo chiến dịch.</p>`+roster+missingRows;
}
