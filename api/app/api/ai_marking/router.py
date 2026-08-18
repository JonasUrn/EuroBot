from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(prefix="/ai", tags=["ai-marking"])

# The CEN-CENELEC interoperability standard for AI content marking is not
# expected before Feb 2027, and AI Act Art. 50(2) applies from 2 Dec 2026.
MARKING_METHOD = "metadata"
SPEC_STATUS = "pending_cen_cenelec"


class WatermarkDetectionResponse(BaseModel):
    """
    Declares how this deployment marks AI output, and that statistical
    watermark detection is not implemented.

    Answering 200 with `implemented: false` rather than 404 or 501 is the point
    of the stub: an interoperability probe gets a truthful, machine-readable
    description of the marking scheme actually in use instead of an error it
    cannot distinguish from a broken deployment.
    """

    implemented: bool
    marking_method: str
    spec_status: str
    detail: str


@router.get("/watermark-detection", response_model=WatermarkDetectionResponse)
async def watermark_detection() -> WatermarkDetectionResponse:
    """
    Interoperability stub for AI Act Art. 50(2).

    EuroBot marks AI output with machine-readable metadata (`ai_generated` on
    every stored message and on exported transcripts), not with statistical
    watermarking. Token-sampling watermarks require access to model logits,
    which a hosted-inference deployment does not have; that is a consequence of
    the EU-hosted-provider decision in Task F1, not an oversight.

    Deliberately unauthenticated: its whole purpose is to be reachable by an
    external conformance checker, and it discloses nothing but this policy.
    """
    return WatermarkDetectionResponse(
        implemented=False,
        marking_method=MARKING_METHOD,
        spec_status=SPEC_STATUS,
        detail=(
            "AI-generated content is marked with machine-readable metadata "
            "(ai_generated) on stored messages and exported transcripts. "
            "Statistical watermark detection is not implemented pending the "
            "CEN-CENELEC interoperability standard; it requires logit access "
            "unavailable with hosted inference."
        ),
    )
