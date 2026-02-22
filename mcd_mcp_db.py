from typing import Any

import logging
import os
import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

# Initialize FastMCP server
mcp = FastMCP("mcd_mcp_db", port=8000)

# Constants
MCD_PAAS_API_BASE = os.environ["MCD_PAAS_API_BASE"]
MCD_PAAS_API = "sinfoniacloud/api"
USER_AGENT = "sinfoniacloud/api"
API_DB_TABLE_DEFINITION = "DbTableDefinitionSearchRESTFacade.json"
API_LOGIN = "Login.json"

# Credentials from environment
LOGIN_COMPANY_CD = os.environ["LOGIN_COMPANY_CD"]
LOGIN_USER_ID = os.environ["LOGIN_USER_ID"]
LOGIN_PASSWORD = os.environ["LOGIN_PASSWORD"]
LOGIN_BRANCH_NAME = os.environ["LOGIN_BRANCH_NAME"]

# Shared session cookie storage
_session_cookie: str | None = None


async def login() -> str:
    """Log in to the MCD PaaS API and return the JSESSIONID cookie."""
    global _session_cookie
    url = f"{MCD_PAAS_API_BASE}/{MCD_PAAS_API}/{API_LOGIN}"
    payload = {
        "body": {
            "companyCD": LOGIN_COMPANY_CD,
            "userID": LOGIN_USER_ID,
            "password": LOGIN_PASSWORD,
            "branchName": LOGIN_BRANCH_NAME,
        },
        "qt": False,
    }
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    async with httpx.AsyncClient() as client:
        response = await client.post(url, json=payload, headers=headers, timeout=30.0)
        response.raise_for_status()
        jsessionid = response.cookies.get("JSESSIONID")
        if not jsessionid:
            raise RuntimeError("Login succeeded but no JSESSIONID cookie in response")
        _session_cookie = jsessionid
        logging.info("Logged in successfully")
        return jsessionid


async def make_db_request(url: str) -> dict[str, Any] | None:
    """Make a request to the MCD PaaS API with proper error handling."""
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    cookies = {}
    if _session_cookie:
        cookies["JSESSIONID"] = _session_cookie
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers, cookies=cookies, timeout=30.0)
            response.raise_for_status()
            return response.json()
        except Exception:
            logging.error(f"Error making request to {url}", exc_info=True)
            raise
        


def format_table_definition(entry: dict) -> str:
    """Format a table definition entry into a readable string."""
    return f"""
categoryName: {entry.get("categoryName", "Unknown")}
dbTableLogicalName: {entry.get("dbTableLogicalName", "Unknown")}
dbTableName: {entry.get("dbTableName", "Unknown")}
createDate: {entry.get("createDate", "Unknown")}
createTime: {entry.get("createTime", "Unknown")}
createdBy: {entry.get("createdBy", "Unknown")}
updateDate: {entry.get("updateDate", "Unknown")}
updateTime: {entry.get("updateTime", "Unknown")}
updatedBy: {entry.get("updatedBy", "Unknown")}
"""

def is_valid_response(data: dict[str, Any] | None) -> bool:
    """Check if the response data is valid and contains expected items."""
    logging.info(f"Validating response data: {data}")

    if data is None:
        return False

    if data.get("isError"):
        logging.error(f"API error: {data.get('errorInfo', {}).get('message', 'No message provided')}")
        return False

    if "body" not in data:
        return False

    return True

@mcp.tool()
async def get_db_table_definition(categoryName: str, tableName: str) -> str:
    """Get database table definition

    Args:
        categoryName: category name
        tableName: table name
    """
    url = f"{MCD_PAAS_API_BASE}/{MCD_PAAS_API}/{API_DB_TABLE_DEFINITION}"
    has_category_name = False
    if categoryName:
        url += f"?categoryName={categoryName}"
        has_category_name = True
    
    if has_category_name:
        url += f"&tableName={tableName}"
    else:
        url += f"?tableName={tableName}"

    global _session_cookie

    # Ensure we have a valid session
    if not _session_cookie:
        await login()

    data = await make_db_request(url)

    # If auth failed, re-login once and retry
    if not is_valid_response(data):
        logging.info("Request failed, attempting re-login and retry")
        await login()
        data = await make_db_request(url)

    if not is_valid_response(data):
        return "Unable to fetch database table definition."
 

    alerts = [format_table_definition(table_definition) for table_definition in data["body"]["_obj0"]]
    return "\n---\n".join(alerts)


# @mcp.tool()
# async def get_forecast(latitude: float, longitude: float) -> str:
#     """Get weather forecast for a location.

#     Args:
#         latitude: Latitude of the location
#         longitude: Longitude of the location
#     """
#     # First get the forecast grid endpoint
#     points_url = f"{NWS_API_BASE}/points/{latitude},{longitude}"
#     points_data = await make_nws_request(points_url)

#     if not points_data:
#         return "Unable to fetch forecast data for this location."

#     # Get the forecast URL from the points response
#     forecast_url = points_data["properties"]["forecast"]
#     forecast_data = await make_nws_request(forecast_url)

#     if not forecast_data:
#         return "Unable to fetch detailed forecast."

#     # Format the periods into a readable forecast
#     periods = forecast_data["properties"]["periods"]
#     forecasts = []
#     for period in periods[:5]:  # Only show next 5 periods
#         forecast = f"""
# {period["name"]}:
# Temperature: {period["temperature"]}°{period["temperatureUnit"]}
# Wind: {period["windSpeed"]} {period["windDirection"]}
# Forecast: {period["detailedForecast"]}
# """
#         forecasts.append(forecast)

#     return "\n---\n".join(forecasts)