from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .schemas import DocumentUploadInput

class CleanInput(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra='forbid')

class ProfileInput(CleanInput):
    name:str=Field(min_length=2,max_length=100)
    phone:str=Field(default='',pattern=r'^[0-9+()\- ]{0,25}$')
    locality:str=Field(default='',max_length=160)

class CitizenRegister(ProfileInput):
    email:str=Field(pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password:str=Field(min_length=8,max_length=100)

class SubmissionInput(CleanInput):
    kind:Literal['Application','Complaint']
    title:str=Field(min_length=3,max_length=160)
    description:str=Field(min_length=10,max_length=4000)
    department_id:int
    documents:list[DocumentUploadInput]=Field(default_factory=list,max_length=5)

class AssistedInput(SubmissionInput):
    applicant_name:str=Field(min_length=2,max_length=100)
    phone:str=Field(default='',pattern=r'^[0-9+()\- ]{0,25}$')

class ReceiptInput(CleanInput):
    file_id:str=Field(pattern=r'^GOV-\d{4}-\d{4,8}$')
    access_code:str=Field(min_length=12,max_length=100)

class PublicMessage(CleanInput):
    text:str=Field(min_length=3,max_length=2000)
