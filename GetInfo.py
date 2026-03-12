from docx import Document
import re
class GetInfo:
    def __init__(self):
        self.requirements = {}
    @staticmethod
    def _clean(text: str) -> str:
        return text.strip().strip(":")

    @staticmethod
    def _after_colon(line: str) -> str:
        if ":" in line:
            return line.split(":", 1)[1].strip()
        return ""
    @staticmethod
    def _safe_float(s: str) -> float:
        try:
            return float(re.sub(r"[^\d.]", "", s))
        except (ValueError, TypeError):
            return 0.0
    @staticmethod
    def _safe_int(s: str) -> int:
        try:
            return int(re.sub(r"[^\d]", "", s))
        except (ValueError, TypeError):
            return 0
    def parse_doc(self, file_path: str) -> dict:
        doc = Document(file_path)

        departments: list[dict] = []
        rooms:       list[dict] = []
        in_departments    = False
        in_rooms          = False
        in_building       = False
        in_network        = False
        in_wireless       = False
        in_hardware       = False

        section_headers = {
            "company information":       "company",
            "building configuration":    "building",
            "departments":               "departments",
            "room configuration":        "rooms",
            "network infrastructure":    "network",
            "wireless":                  "wireless",
            "hardware":                  "hardware",
        }
        for para in doc.paragraphs:
            raw  = para.text
            line = raw.strip()
            if not line or set(line) <= {"-", "=", " "}:
                continue
            lower = line.lower()
            matched_section = None
            for header_key, section_name in section_headers.items():
                if header_key in lower:
                    matched_section = section_name
                    break
            if matched_section:
                in_departments = matched_section == "departments"
                in_rooms       = matched_section == "rooms"
                in_building    = matched_section == "building"
                in_network     = matched_section == "network"
                in_wireless    = matched_section == "wireless"
                in_hardware    = matched_section == "hardware"
                continue
            if "company name" in lower:
                self.requirements["company_name"] = self._after_colon(line)
            elif "total staff" in lower or "num employees" in lower or "employees" in lower:
                self.requirements["num_employees"] = self._safe_int(self._after_colon(line))
            elif "budget" in lower:
                self.requirements["budget_usd"] = self._safe_float(self._after_colon(line))
            elif in_building:
                if "length" in lower:
                    self.requirements["building_length"] = self._safe_float(self._after_colon(line))
                elif "width" in lower:
                    self.requirements["building_width"] = self._safe_float(self._after_colon(line))
                elif "floor" in lower:
                    self.requirements["num_floors"] = self._safe_int(self._after_colon(line))
            elif in_departments and ":" in line:
                parts = line.split(":")
                if len(parts) == 2:
                    dept_name = parts[0].strip()
                    host_str  = parts[1].strip()
                    if re.search(r"\d", host_str) and "department" not in dept_name.lower():
                        departments.append({
                            "name":  dept_name,
                            "hosts": self._safe_int(host_str)
                        })
            elif in_rooms and ":" in line:
                parts = line.split(":")
                if len(parts) == 2:
                    room_type = parts[0].strip()
                    count_str = parts[1].strip()
                    if re.search(r"\d", count_str):
                        rooms.append({
                            "type":  room_type,
                            "count": self._safe_int(count_str)
                        })
            elif in_network:
                if "network room" in lower or "location" in lower:
                    self.requirements["network_room_location"] = self._after_colon(line)
                elif "bandwidth" in lower:
                    self.requirements["internet_bandwidth"] = self._after_colon(line)
                elif "growth" in lower:
                    self.requirements["expected_growth"] = self._safe_float(self._after_colon(line))
            elif in_wireless:
                if "coverage" in lower:
                    self.requirements["coverage_type"] = self._after_colon(line)
            elif in_hardware:
                if "vendor" in lower:
                    self.requirements["vendor_preference"] = self._after_colon(line)
                elif "tier" in lower:
                    self.requirements["device_tier"] = self._after_colon(line)

        self.requirements["departments"] = departments
        self.requirements["rooms"]       = rooms
        self.requirements.setdefault("internet_access", True)
        self.requirements.setdefault("redundancy",      False)
        self.requirements.setdefault("vpn_required",    False)
        self.requirements.setdefault("wireless",        True)
        self.requirements.setdefault("num_floors",      1)
        self.requirements.setdefault("expected_growth", 20)
        return self.requirements
