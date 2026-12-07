import SupportAgentOutlinedIcon from '@mui/icons-material/SupportAgentOutlined';
import OfficeCard from '../OfficeCard';
import { STRINGS } from '../../../constants';
import { colors } from '../../../theme';

const HandoffCard = ({ office }) => (
  <OfficeCard
    icon={SupportAgentOutlinedIcon}
    accent={colors.primary}
    background="#F0FDFA"
    title={STRINGS.handoffTitle}
    body={`${office.name}. ${STRINGS.handoffBody}`}
    office={office}
    primaryLabel={STRINGS.handoffTitle}
    buttonColor="primary"
  />
);

export default HandoffCard;
