from packages.ai_core.profile_quality import creator_role_signal

def test_manufacturer_identity_is_reviewed_before_default_koc_recommendations():
    signal=creator_role_signal({'display_name':'LINH XƯỞNG TÚI','bio':'Xưởng sản xuất túi và phụ kiện'})
    assert signal['requires_role_review'] and not signal['eligible_for_default_recommendation']
    assert not signal['verified_consumer_role']

def test_normal_affiliate_contact_is_not_mistaken_for_a_manufacturer():
    signal=creator_role_signal({'display_name':'Win Review','bio':'Mình review đồ công nghệ, xem link trong giỏ hàng'})
    assert signal['eligible_for_default_recommendation'] and not signal['verified_consumer_role']

def test_a_person_named_bao_is_not_automatically_a_newspaper():
    assert creator_role_signal({'display_name':'Bảo Anh Review','bio':'Review trải nghiệm cá nhân'})['eligible_for_default_recommendation']
    assert not creator_role_signal({'display_name':'Báo Thái Nguyên','bio':'Cơ quan của Đảng bộ tỉnh'})['eligible_for_default_recommendation']
