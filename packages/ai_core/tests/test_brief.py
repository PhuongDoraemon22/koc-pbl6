import pytest
from packages.ai_core.brief import extract_brief


def test_explicit_filters_are_editable_and_keep_budget_separate_from_fee():
    result=extract_brief('Tìm KOC skincare trên TikTok, ngân sách 50 triệu đồng.')
    assert result['suggested_filters']=={'category':'Mỹ phẩm','platform':'TikTok'}
    assert result['money_mentions']==[{'amount_vnd':50000000.,'scope':'campaign','evidence':'50 trieu dong','is_confirmed_fee':False}]
    assert result['requires_confirmation'] and not result['automatically_persisted']


@pytest.mark.parametrize('amount,expected',[('5,5 triệu',5500000),('5tr',5000000),('5.000.000đ',5000000),('500k',500000),('2 tỷ đồng',2000000000)])
def test_vietnamese_money_units(amount,expected):
    result=extract_brief('Phí mỗi KOC '+amount)
    assert result['money_mentions'][0]['amount_vnd']==expected
    assert result['money_mentions'][0]['scope']=='per_koc'


def test_kpi_is_not_budget_and_unknown_data_stays_empty():
    result=extract_brief('Mục tiêu 5 triệu lượt xem, cần phong cách gần gũi')
    assert result['money_mentions']==[] and result['suggested_filters']=={'category':'','platform':''}


def test_multiple_industries_and_platforms_need_selection():
    result=extract_brief('KOC mỹ phẩm và thời trang nữ trên TikTok hoặc YouTube')
    assert len(result['category_candidates'])==2 and len(result['platform_candidates'])==2
    assert result['suggested_filters']=={'category':'','platform':''}


def test_negated_platform_not_selected_and_word_boundaries_respected():
    result=extract_brief('Tìm Facebooker mỹ phẩm; không dùng Facebook, chọn TikTok')
    assert result['suggested_filters']['platform']=='TikTok'


def test_brief_suggestions_do_not_echo_contacts_or_invent_sources():
    result=extract_brief('Liên hệ 0901234567 hoặc contact@example.com để bàn ngân sách')
    assert not result['category_candidates'] and not result['money_mentions']
    assert '0901234567' not in str(result) and 'contact@example.com' not in str(result)
