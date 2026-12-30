"""Conservative source-role signals; these never change account permissions."""
import re
from .vietnamese import fold

VERSION='public_profile_role_signals_vi_v1'

def creator_role_signal(profile):
    name=fold(profile.get('display_name') or '')
    bio=fold(profile.get('bio') or (profile.get('metadata') or {}).get('bio') or '')
    flags=[]
    if re.search(r'\b(xuong|tong kho|nha san xuat)\b',name) or any(term in bio for term in ('xuong san xuat','chuyen si','tong kho','si le toan quoc')):
        flags.append('Hồ sơ có dấu hiệu nhà sản xuất/phân phối; cần xác minh vai trò KOC trước khi đề xuất.')
    if any(term in bio for term in ('co quan cua dang bo','co quan ngon luan','thong tan xa','dai truyen hinh')):
        flags.append('Nguồn tự giới thiệu là báo chí/truyền thông, chưa xác minh vai trò KOC tiêu dùng.')
    return {'requires_role_review':bool(flags),'eligible_for_default_recommendation':not flags,
        'reasons':flags,'rule_version':VERSION,'verified_consumer_role':False}
