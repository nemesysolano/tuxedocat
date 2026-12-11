#ifndef __SIGNAL_REASON_H__
#define __SIGNAL_REASON_H__

#include <string>

namespace data {
    class SignalReason {
        private:
            enum class Value {
                NONE = -1,
                CONTINUATION = 0,
                REVERSAL = 1
            };

        public:
            static const SignalReason NONE;
            static const SignalReason CONTINUATION;
            static const SignalReason REVERSAL;

            constexpr bool operator==(const SignalReason & other) const noexcept = default;
            
            explicit constexpr operator const std::string&() const noexcept {
                switch(value_) {
                    case Value::NONE:
                        return NONE_NAME;

                    case Value::CONTINUATION:
                        return CONTINUATION_NAME;

                    case Value::REVERSAL:
                        return REVERSAL_NAME;
                }
            }

        private:
            static inline const std::string NONE_NAME{"NONE"};
            static inline const std::string CONTINUATION_NAME{"CONTINUATION"};
            static inline const std::string REVERSAL_NAME{"REVERSAL"};

            Value value_;

            explicit constexpr SignalReason(Value value) noexcept : value_(value) {}
    };
}

#endif