package service

import "fmt"

func errBadTie(mode string) error {
	return fmt.Errorf("未知持平取舍模式 %q，可用 spare-high-priority 或 remove-high-priority", mode)
}

func errNoPlan() error {
	return fmt.Errorf("内部错误：每条检修线都有可行视角，但未生成联合方案")
}
