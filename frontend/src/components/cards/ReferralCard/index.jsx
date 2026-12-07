import AltRouteIcon from '@mui/icons-material/AltRoute';
import OfficeCard from '../OfficeCard';
import { STRINGS } from '../../../constants';
import { colors } from '../../../theme';

// primary = the question belongs to this office; otherwise it's an "also relevant" pointer
const ReferralCard = ({ office, primary = true }) => (
  <OfficeCard
    icon={AltRouteIcon}
    accent={colors.referral}
    background={colors.referralBg}
    eyebrow={primary ? STRINGS.referralTitle : STRINGS.alsoRelevant}
    title={office.name}
    body={`Handles ${office.handles}.`}
    office={office}
    primaryLabel={`Go to ${office.name.split(' (')[0]}`}
    buttonColor="secondary"
  />
);

export default ReferralCard;
