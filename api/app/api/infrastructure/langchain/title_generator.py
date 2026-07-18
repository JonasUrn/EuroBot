from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.api.infrastructure.langchain.config import LangChainConfig
from app.api.infrastructure.langchain.llm import get_llm


class TitleGenerator:
    def __init__(self):
        self.llm = get_llm(streaming=False)
        self.prompt = ChatPromptTemplate.from_template(
            LangChainConfig.TITLE_GENERATION_PROMPT
        )
        self.chain = self.prompt | self.llm | StrOutputParser()

    async def generate_title(self, first_message: str) -> str:
        title = await self.chain.ainvoke({"message": first_message})
        return title.strip().strip('"').strip("'")[:100]


def get_title_generator() -> TitleGenerator:
    return TitleGenerator()
