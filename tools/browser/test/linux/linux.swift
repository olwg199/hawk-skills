import Foundation
import Virtualization

final class Shutdown: NSObject, VZVirtualMachineDelegate {
    func guestDidStop(_ virtualMachine: VZVirtualMachine) { exit(0) }
    func virtualMachine(_ virtualMachine: VZVirtualMachine, didStopWithError error: Error) {
        print(error.localizedDescription)
        exit(1)
    }
}

let root = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
let config = VZVirtualMachineConfiguration()
config.cpuCount = 4
config.memorySize = 4 * 1024 * 1024 * 1024
let loader = VZLinuxBootLoader(kernelURL: root.appendingPathComponent("kernel"))
loader.initialRamdiskURL = root.appendingPathComponent("initrd")
loader.commandLine = "console=hvc0 quiet panic=-1 rdinit=/init"
config.bootLoader = loader
let port = VZVirtioConsoleDeviceSerialPortConfiguration()
port.attachment = VZFileHandleSerialPortAttachment(fileHandleForReading: .standardInput, fileHandleForWriting: .standardOutput)
config.serialPorts = [port]
config.entropyDevices = [VZVirtioEntropyDeviceConfiguration()]
guard config.networkDevices.isEmpty, config.storageDevices.isEmpty, config.directorySharingDevices.isEmpty, config.socketDevices.isEmpty else { exit(2) }
try config.validate()
let vm = VZVirtualMachine(configuration: config)
let delegate = Shutdown()
vm.delegate = delegate
vm.start { result in
    if case .failure(let error) = result {
        print(error.localizedDescription)
        exit(1)
    }
}
dispatchMain()
