import { Box, IconButton, Tooltip, Typography } from '@mui/material';
import ThumbUpAltOutlinedIcon from '@mui/icons-material/ThumbUpAltOutlined';
import ThumbDownAltOutlinedIcon from '@mui/icons-material/ThumbDownAltOutlined';
import { STRINGS } from '../../../constants';

// value: undefined (not rated) | true | false
const FeedbackBar = ({ value, onRate }) => (
  <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mt: 1 }}>
    {value === undefined ? (
      <>
        <Typography variant="caption" color="text.secondary" sx={{ mr: 0.5 }}>{STRINGS.feedbackPrompt}</Typography>
        <Tooltip title="Helpful">
          <IconButton size="small" aria-label="Helpful" onClick={() => onRate(true)}>
            <ThumbUpAltOutlinedIcon fontSize="inherit" />
          </IconButton>
        </Tooltip>
        <Tooltip title="Not helpful (sends it to staff)">
          <IconButton size="small" aria-label="Not helpful" onClick={() => onRate(false)}>
            <ThumbDownAltOutlinedIcon fontSize="inherit" />
          </IconButton>
        </Tooltip>
      </>
    ) : (
      <Typography variant="caption" color="text.secondary">
        {value ? STRINGS.feedbackThanks : STRINGS.feedbackEscalated}
      </Typography>
    )}
  </Box>
);

export default FeedbackBar;
