from pydantic import BaseModel, ConfigDict


class LanguageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    language_code: str
    display_name: str


class CurrencyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency_code: str
    currency_name: str
    minor_unit_digits: int
