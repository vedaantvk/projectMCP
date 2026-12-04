import asyncio
import sys
from pathlib import Path
from mcp import Client, StdioServerParameters

from google import genai
from dotenv import load_dotenv
import os
import json

from google.genai import types

load_dotenv()

gemini = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

SERVER_PATH = Path(__file__).parent / "server.py"

async def main():

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_PATH)]
    )

    async with Client(server_params) as client:

        tools = await client.list_tools()

        gemini_functions = []

        for tool in tools.tools:
            gemini_functions.append(
                types.FunctionDeclaration(
                    name=tool.name,
                    description=tool.description or "",
                    parameters_json_schema=tool.input_schema
                )
            )

        gemini_tool = types.Tool(
            function_declarations=gemini_functions
        )

        user_query = input("\nAsk something about your files: ")

        response = gemini.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=user_query,
            config=types.GenerateContentConfig(
                tools=[gemini_tool]
            )
        )

        print("\nGemini:", response.text)

        print(f"\nGemini can access {len(gemini_functions)} functions.")

        print("Connected to MCP Server!")
        print("\nAvailable tools:")

        for tool in tools.tools:
            print(tool.name)

asyncio.run(main())