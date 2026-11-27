#include "SignalReason.h"

namespace data {
    const SignalReason SignalReason::NONE{Value::NONE};
    const SignalReason SignalReason::CONTINUATION{Value::CONTINUATION};
    const SignalReason SignalReason::REVERSAL{Value::REVERSAL};
}