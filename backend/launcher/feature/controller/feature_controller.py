from fastapi import APIRouter

from ..model.feature_model import FeatureUploadRequest, FeatureUploadResult
from ..service.feature_service import FeatureService

router = APIRouter(prefix="/feature")

@router.get("")
def feature():
    return {"message": "Feature Engineering Page"}


@router.post("/upload")
def upload_feature_file(data: FeatureUploadRequest) -> FeatureUploadResult:
    return FeatureService().save_upload(data)
