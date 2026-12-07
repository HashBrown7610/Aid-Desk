import { ButtonBase, Typography } from '@mui/material';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import { colors } from '../../../theme';

const QuestionButton = ({ question, onClick, disabled }) => (
  <ButtonBase
    onClick={() => onClick(question)}
    disabled={disabled}
    sx={{
      width: '100%',
      justifyContent: 'space-between',
      textAlign: 'left',
      gap: 1,
      px: 1.5,
      py: 1.1,
      borderRadius: 2,
      border: `1px solid ${colors.border}`,
      bgcolor: colors.surface,
      transition: 'all .15s',
      '&:hover': { borderColor: colors.primary, bgcolor: colors.primaryLight },
      '&.Mui-disabled': { opacity: 0.5 },
    }}
  >
    <Typography variant="body2" sx={{ fontWeight: 500 }}>{question}</Typography>
    <ChevronRightIcon fontSize="small" sx={{ color: colors.textMuted }} />
  </ButtonBase>
);

export default QuestionButton;
