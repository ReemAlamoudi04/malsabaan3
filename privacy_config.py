"""Explicit deployment facts and proposed retention defaults; not legal approval."""
from dataclasses import dataclass

POLICY_VERSION = '2026-11-22.1'

@dataclass(frozen=True)
class PrivacyConfig:
    provider: str = 'Streamlit Community Cloud (Snowflake)'
    country: str = 'United States'
    requests_days: int = 30
    analytics_days: int = 30
    security_days: int = 90
    dsr_days: int = 730
    approved: bool = False

    def public(self):
        return dict(version=POLICY_VERSION, provider=self.provider, country=self.country,
                    requestsDays=self.requests_days, analyticsDays=self.analytics_days,
                    securityDays=self.security_days, dsrDays=self.dsr_days, approved=self.approved)

    @classmethod
    def load(cls, get):
        def days(key, default):
            value = int(get(key, str(default)))
            if not 1 <= value <= 3650:
                raise ValueError('Invalid retention configuration')
            return value
        return cls(provider=get('DATA_HOSTING_PROVIDER', cls.provider),
                   country=get('DATA_HOSTING_COUNTRY', cls.country),
                   requests_days=days('REQUEST_RETENTION_DAYS',30),
                   analytics_days=days('ANALYTICS_RETENTION_DAYS',30),
                   security_days=days('SECURITY_RETENTION_DAYS',90),
                   dsr_days=days('DSR_RETENTION_DAYS',730),
                   approved=get('PRIVACY_CONFIGURATION_APPROVED','false').lower()=='true')
