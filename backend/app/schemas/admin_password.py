from pydantic import BaseModel, ConfigDict, Field, model_validator


class AdminPasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=512)
    new_password: str = Field(min_length=12, max_length=128)
    new_password_confirmation: str = Field(min_length=12, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self) -> "AdminPasswordChangeRequest":
        if self.new_password != self.new_password_confirmation:
            raise ValueError("new password confirmation does not match")
        return self


class AdminPasswordChangeResponse(BaseModel):
    message: str = "Password changed; please sign in again"
