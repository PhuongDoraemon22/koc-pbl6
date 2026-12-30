import re

from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
FREE_DOMAINS = {"gmail.com", "yahoo.com", "yahoo.com.vn", "outlook.com", "hotmail.com", "icloud.com"}


def normalize_email(value: str) -> str:
    value = value.strip().lower()
    if len(value) > 254 or not EMAIL_PATTERN.fullmatch(value):
        raise ValueError("Email không hợp lệ.")
    return value


def strong_password(value: str) -> str:
    if not (8 <= len(value) <= 128 and re.search(r"[A-Z]", value)
            and re.search(r"[a-z]", value) and re.search(r"\d", value)
            and re.search(r"[^\w\s]", value)):
        raise ValueError("Mật khẩu cần 8-128 ký tự, chữ hoa, chữ thường, số và ký tự đặc biệt.")
    return value


class EmailData(BaseModel):
    email: str

    _email = field_validator("email")(normalize_email)


class LoginData(EmailData):
    password: str = Field(min_length=1, max_length=128)


class AccountSecurityData(BaseModel):
    current_password: SecretStr = Field(min_length=1,max_length=128)
    new_password: SecretStr | None = None

    @field_validator('new_password')
    @classmethod
    def valid_new_password(cls,value):
        if value is not None:
            strong_password(value.get_secret_value())
        return value


class RegistrationStart(LoginData):
    full_name: str = Field(min_length=3, max_length=150)

    _password = field_validator("password")(strong_password)


class VerificationData(BaseModel):
    email: str
    token: str = Field(pattern=r"^\d{6,8}$")

    _email = field_validator("email")(normalize_email)


class RegistrationData(BaseModel):
    company_name: str = Field(min_length=3, max_length=200)
    tax_code: str = Field(pattern=r"^\d{10}(-?\d{3})?$")
    address: str = Field(min_length=10, max_length=500)
    industry: str = Field(min_length=1, max_length=100)
    company_email: str
    phone: str = Field(pattern=r"^0\d{9}$")
    website: str = Field(default="", max_length=200)
    full_name: str = Field(min_length=3, max_length=150)
    representative_position: str
    identity_number: str = Field(pattern=r"^\d{12}$")
    email: str
    agree_truth: bool
    agree_terms: bool
    agree_verification: bool

    _emails = field_validator("email", "company_email")(normalize_email)

    @model_validator(mode="after")
    def validate_company(self):
        domain = self.company_email.rsplit("@", 1)[1]
        if domain in FREE_DOMAINS:
            raise ValueError("Dùng email theo tên miền doanh nghiệp.")
        if self.email.rsplit("@", 1)[1] != domain:
            raise ValueError("Email đăng nhập phải cùng tên miền doanh nghiệp.")
        if self.representative_position not in {"Người đại diện theo pháp luật", "Người được uỷ quyền"}:
            raise ValueError("Chức danh người đại diện không hợp lệ.")
        if not all((self.agree_truth, self.agree_terms, self.agree_verification)):
            raise ValueError("Cần đồng ý cả ba cam kết để gửi hồ sơ.")
        if self.website and not re.fullmatch(r"(https?://)?[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(/[^\s]*)?", self.website):
            raise ValueError("Website không hợp lệ.")
        return self


class ActivationData(RegistrationStart):
    invite_code: str = Field(min_length=8, max_length=64)


class ReviewData(BaseModel):
    decision: str = Field(pattern=r"^(approve|reject)$")
    note: str = Field(default="", max_length=2000)
    documents_checked: bool = False
    tax_checked: bool = False

    @model_validator(mode="after")
    def validate_decision(self):
        if self.decision == "approve" and not (self.documents_checked and self.tax_checked):
            raise ValueError("Cần xác nhận đã đối chiếu MST và giấy tờ trước khi phê duyệt.")
        if self.decision == "reject" and not self.note.strip():
            raise ValueError("Vui lòng nhập lý do từ chối.")
        return self
