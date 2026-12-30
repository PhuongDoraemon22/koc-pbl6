"""Editable Vietnamese brief suggestions with explicit language evidence.

These are deterministic extraction rules, not a trained intent model. Money
mentions retain their scope so campaign budgets never become creator fees.
"""
import re
from decimal import Decimal

from .vietnamese import fold,normalize_text,redact_contact

VERSION='vi-brief-filters-v2'
CATEGORIES={
 'Chăm sóc cá nhân':('cham soc ca nhan','dau goi','sua tam','kem danh rang','sua rua mat','kem duong the','nuoc hoa','lan khu mui','ve sinh ca nhan'),
 'Dành cho bé':('danh cho be','me va be','bim sua','ta em be','xe day','sua cong thuc','may hut sua','binh sua','dieu em be','do so sinh'),
 'Giày dép':('giay dep','giay sneaker','giay the thao','dep sandal','giay chay bo','giay cao got','giay da','dep le'),
 'May mặc':('may mac','vai may','may do','quan ao','trang phuc','thoi trang'),
 'Mỹ phẩm':('my pham','skincare','cham soc da','trang diem','son moi','kem chong nang','serum','nuoc tay trang','kem nen','phan phu','retinol','makeup'),
 'Nhà bếp':('nha bep','dung cu bep','noi chao','dao thot','chao chong dinh','noi ap suat','may xay','may ep','bep dien','do dung nha bep'),
 'Nhà cửa':('nha cua','noi that','trang tri nha','decor','chan ga goi','rem cua','den trang tri','do trang tri nha'),
 'Phương tiện cơ giới':('phuong tien co gioi','o to','xe may','phu tung xe','xe dien','xe hoi','phu kien o to'),
 'Phụ kiện':('phu kien','trang suc','dong ho','kinh mat','phu kien thoi trang','day chuyen','vong tay'),
 'Quần áo nam':('quan ao nam','thoi trang nam','ao thun nam','so mi nam','quan jean nam','do cong so nam'),
 'Quần áo trẻ em':('quan ao tre em','thoi trang tre em','do so sinh','quan ao be trai','quan ao be gai','do cho be mac'),
 'Sức khỏe':('suc khoe','thuc pham chuc nang','vitamin','thiet bi y te','thuc pham bo sung','dinh duong','cham soc suc khoe','thiet bi cham soc suc khoe'),
 'Thiết bị gia dụng':('thiet bi gia dung','may hut bui','noi chien','may giat','tu lanh','may loc khong khi','may loc nuoc','may lanh','may rua chen'),
 'Thiết bị điện tử':('thiet bi dien tu','dien thoai','laptop','may tinh','tai nghe','may tinh bang','camera','loa bluetooth','tivi','smartphone'),
 'Thể thao':('the thao','tap gym','yoga','vot cau long','chay bo','do tap gym','do the thao','bong da','phu kien the thao'),
 'Thời trang nữ':('thoi trang nu','quan ao nu','vay dam','dam nu','ao nu','quan jean nu','do cong so nu'),
 'Túi':('tui xach','tui deo','balo','ba lo','tui tote','vali','tui du lich'),
 'Tạp hóa':('tap hoa','do an','do uong','banh keo','thuc pham','ca phe','tra sua','mi an lien','dac san','snack'),
 'Đồ chơi':('do choi','mo hinh','lego','gau bong','bup be','do choi tre em','xep hinh'),
}
PLATFORMS={'TikTok':('tiktok','tik tok'),'YouTube':('youtube','you tube'),
           'Facebook':('facebook','fb'),'Instagram':('instagram','insta')}
MONEY=re.compile(r'(?<![\w.,])(?P<amount>\d{1,3}(?:[.,]\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)\s*(?P<unit>trieu(?:\s+dong)?|ty(?:\s+dong)?|tr\b|nghin(?:\s+dong)?|ngan(?:\s+dong)?|k\b|vnd\b|dong\b|d\b)(?!\w)')


def _mentions(text,choices):
    result=[]
    for label,terms in choices.items():
        found=[]
        for term in terms:
            for match in re.finditer(r'(?<!\w)'+re.escape(term)+r'(?!\w)',text):
                before=text[max(0,match.start()-32):match.start()]
                if re.search(r'(?:khong|ko|khong can|khong dung|loai tru|tru)\s*$',before):continue
                found.append(match.group())
        if found:result.append({'value':label,'evidence':sorted(set(found))})
    # Keep a specific clothing segment when the same phrase also matches the
    # broad "May mặc" bucket (for example, "thời trang nữ").
    specific_clothing={'Quần áo nam','Quần áo trẻ em','Thời trang nữ'}
    if any(row['value'] in specific_clothing for row in result):
        result=[row for row in result if row['value']!='May mặc']
    if any(row['value']=='Quần áo trẻ em' for row in result):
        result=[row for row in result if row['value']!='Dành cho bé']
    # Supplements belong to health; do not add the grocery bucket from the
    # shared phrase "thực phẩm".
    if any(term in text for term in ('thuc pham bo sung','thuc pham chuc nang','vitamin')):
        result=[row for row in result if row['value']!='Tạp hóa']
    # Do not suggest a broad sports filter from "giày thể thao" alone.
    sport_terms=('tap gym','yoga','vot cau long','chay bo','bong da','do tap gym','do the thao','phu kien the thao')
    if any(row['value']=='Giày dép' for row in result) and not any(term in text for term in sport_terms):
        result=[row for row in result if row['value']!='Thể thao']
    return result


def extract_brief(text):
    text=fold(normalize_text(re.sub(r'\[(?:điện thoại|email|tài khoản)\]',' ',redact_contact(text))))
    categories=_mentions(text,CATEGORIES);platforms=_mentions(text,PLATFORMS)
    money=[]
    for match in MONEY.finditer(text):
        around=text[max(0,match.start()-45):min(len(text),match.end()+30)]
        # "5 triệu lượt xem" is a KPI, not a monetary amount.
        if re.match(r'\s*(?:luot|view|nguoi|follower)',text[match.end():]):continue
        unit=match['unit'];raw=match['amount']
        multiplier=10**9 if unit.startswith('ty') else 10**6 if unit.startswith(('trieu','tr')) else 1000 if unit.startswith(('nghin','ngan','k')) else 1
        if not re.search(r'phi|gia|ngan sach|chi phi|dong|vnd|budget',around) and unit not in ('d','vnd','dong'):continue
        if re.fullmatch(r'\d{1,3}(?:[.,]\d{3})+',raw):number=Decimal(raw.replace(',','').replace('.',''))
        else:number=Decimal(raw.replace(',','.'))
        amount=number*multiplier
        if amount<=0 or amount>10**14:continue
        scope='per_koc' if re.search(r'(?:moi|mot|1|/)\s*(?:koc|nguoi|creator)|/\s*(?:bai|video)',around) else 'campaign' if re.search(r'ngan sach|budget|tong chi',around) else 'unspecified'
        money.append({'amount_vnd':float(amount),'scope':scope,'evidence':match.group(),
                      'is_confirmed_fee':False})
    return {'method':'vietnamese_explicit_rules','rule_version':VERSION,
            'category_candidates':categories,'platform_candidates':platforms,'money_mentions':money,
            'suggested_filters':{'category':categories[0]['value'] if len(categories)==1 else '',
                                 'platform':platforms[0]['value'] if len(platforms)==1 else ''},
            'requires_confirmation':True,'automatically_persisted':False,
            'notes':['Có thể sửa các bộ lọc trước khi tìm KOC.',
                     'Ngân sách chiến dịch và phí mỗi KOC là hai thông tin riêng; chưa tự áp dụng số tiền.',
                     'Không thấy từ khóa không có nghĩa là brief không thuộc ngành đó.']}
