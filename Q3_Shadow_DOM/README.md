# Q3 - Shadow DOM Pathfinding & Accessibility Tree

## 1. Objective
Locate target elements inside nested Shadow DOMs
without relying on dynamically generated class names.

## 2. JavaScript Implementation
The shadow_dom.js file recursively searches
accessible open Shadow DOMs using role attributes.

## 3. Testing
- Test: Open Shadow DOM traversal
- Expected Output: Target button detected
- Actual Output: Array(1)
- Status: PASS

## 4. Closed Shadow DOM Limitation
Standard JavaScript cannot access closed Shadow
DOMs using the shadowRoot property.

An authorized testing interface or application
testing hook may be required.

## 5. Accessibility Tree Strategy
Use accessibility roles, states, and relationships
to identify target elements.

Avoid element IDs, CSS selectors, absolute XPath,
and text-content string matching.

## 6. System Prompt
The accessibility-based system prompt is available
in system_prompt.txt.

## 7. Evidence
Screenshot: evidence/Q3_open_shadow_dom.png

## 8. Project Files
- shadow_dom.js
- test_page.html
- system_prompt.txt
- evidence/Q3_open_shadow_dom.png