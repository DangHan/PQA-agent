#!/bin/bash
# Test script for mock mode interactive flow

HOST="http://localhost:8000"

echo "🧪 MOCK MODE TESTING"
echo "=================================================="
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print section
print_section() {
    echo ""
    echo "=================================================="
    echo "📋 $1"
    echo "=================================================="
}

# Function to test request
test_request() {
    local name="$1"
    local input="$2"
    
    print_section "$name"
    echo "📤 Sending:"
    echo "   Input: $input"
    echo ""
    echo "📥 Response:"
    
    response=$(curl -s -X POST "$HOST/check-release" \
        -H "Content-Type: application/json" \
        -d "{\"input_text\": \"$input\"}")
    
    echo "$response" | python -m json.tool 2>/dev/null || echo "$response"
    
    # Check response type
    if echo "$response" | grep -q '"status": "REQUEST_MORE_INFO"'; then
        echo ""
        echo -e "${GREEN}✓ Got REQUEST_MORE_INFO (incomplete input handled correctly)${NC}"
    elif echo "$response" | grep -q '"overall_status"'; then
        echo ""
        echo -e "${GREEN}✓ Got PQA Report (complete input processed)${NC}"
    else
        echo ""
        echo -e "${YELLOW}⚠ Unexpected response format${NC}"
    fi
}

# Check if server is running
echo "🔍 Checking if server is running..."
if ! curl -s "$HOST/docs" > /dev/null 2>&1; then
    echo -e "${RED}✗ Server not running on $HOST${NC}"
    echo "   Please run: python src/agent/api/server.py"
    echo "   Or: uvicorn src.agent.api.server:app --port 8000"
    exit 1
fi
echo -e "${GREEN}✓ Server is running${NC}"

# Test 1: Incomplete input
test_request "TEST 1: Only Project Name (Incomplete)" \
    "Dự án: PROJ1"

# Test 2: Incomplete with time range
test_request "TEST 2: Project + Time Range (Still Incomplete)" \
    "Dự án: PROJ2\nThời gian: 01/01/2026 - 30/06/2026"

# Test 3: Complete input
test_request "TEST 3: Complete Input with 1 Release" \
    "Dự án: PROJ3\nThời gian: 01/01/2026 - 30/06/2026\nRelease 1 - Ngày: 02/03/2026\nSản phẩm bàn giao: Detail Design, Source code"

# Test 4: Multiple releases
test_request "TEST 4: Multiple Releases" \
    "Dự án: PROJ4\nThời gian: 01/01/2026 - 31/12/2026\nRelease 1 - 02/03/2026 - DD, DB Design, Source code\nRelease 2 - 30/06/2026 - IT Report, ST Report\nRelease 3 - 31/12/2026 - Test Evidence, User Guide, Release Note"

# Summary
print_section "TEST SUMMARY"
echo ""
echo "If Test 1 & 2 show 'REQUEST_MORE_INFO': ✓ Validation working"
echo "If Test 3 & 4 show 'PQA Report': ✓ Mock generation working"
echo ""
echo "Next steps:"
echo "  1. Check server logs for any errors"
echo "  2. Run: python test_mock_flow.py (for detailed diagnostics)"
echo "  3. Check .env for USE_MOCK_GRAPH=true"
echo ""
