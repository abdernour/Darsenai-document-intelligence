from fastapi import APIRouter

router = APIRouter()

# POST /extract — document extraction endpoint
@router.post("/extract")
def extract_document():
    pass